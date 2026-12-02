"""OKF v0.3 source contract; YAML execution requires authentic package admission."""

import re
import warnings

from scripts.deployment_auth import ProvisioningError


MAX_FRONTMATTER_BYTES = 32 * 1024
MAX_YAML_EVENTS = 10000
MAX_YAML_DEPTH = 32
MAX_YAML_ALIASES = 32
TAG = "tag:yaml.org,2002:"
CORE_TAGS = {TAG + kind for kind in ("map", "seq", "str", "null", "bool", "int", "float")}
CORE_SCALARS = {
    TAG + "null": re.compile(r"^(?:~|null|Null|NULL|)$"),
    TAG + "bool": re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"),
    TAG + "int": re.compile(r"^(?:[-+]?[0-9]+|0o[0-7]+|0x[0-9a-fA-F]+)$"),
    TAG + "float": re.compile(
        r"^(?:[-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?"
        r"|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))$"),
}


def frontmatter(content):
    """Slice exact delimiter lines without rewriting any source text."""
    lines = content.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        return None
    for position, line in enumerate(lines[1:], 1):
        if line.rstrip("\r\n") == "---":
            value = "".join(lines[1:position])
            if len(value.encode("utf-8")) > MAX_FRONTMATTER_BYTES:
                raise ProvisioningError("okf_frontmatter_limit_exceeded")
            return value
    raise ProvisioningError("okf_frontmatter_unterminated")


def _yaml_source():
    from scripts.package_policy import check_repository

    if not check_repository()["install_approved"]:
        raise ProvisioningError("okf_yaml_acquisition_unverified")
    try:
        from ruamel.yaml import YAML
        from ruamel.yaml.events import (
            AliasEvent, CollectionEndEvent, CollectionStartEvent, DocumentStartEvent,
        )
        from ruamel.yaml.nodes import MappingNode, ScalarNode, SequenceNode
        from ruamel.yaml.resolver import VersionedResolver
    except ImportError:
        raise ProvisioningError("okf_yaml_parser_missing") from None

    class CoreResolver(VersionedResolver):
        @property
        def versioned_resolver(self):
            # YAML 1.2 core resolution, not YAML 1.1 or ruamel's extra implicit
            # timestamp/merge/binary/underscore resolvers. Grammar is library-owned.
            return {None: list(CORE_SCALARS.items())}

    def factory():
        parser = YAML(typ="safe", pure=True)
        parser.version = (1, 2)
        parser.allow_duplicate_keys = False
        parser.Resolver = CoreResolver
        return parser

    return factory, (AliasEvent, CollectionEndEvent, CollectionStartEvent,
                     DocumentStartEvent, MappingNode, ScalarNode, SequenceNode)


def load_mapping(text):
    """Bound syntax and expanded node graphs before safe typed construction.

    This adapter is a source/seam contract, not proof of an installed compliant
    parser. No acquisition verifier is available today, so imports remain denied.
    """
    if len(text.encode("utf-8")) > MAX_FRONTMATTER_BYTES:
        raise ProvisioningError("okf_frontmatter_limit_exceeded")
    factory, classes = _yaml_source()
    with warnings.catch_warnings():
        # Some YAML warnings include source snippets (e.g. reused anchors).
        warnings.simplefilter("error")
        return _load_mapping(text, factory, classes)


def _load_mapping(text, factory, classes):
    Alias, End, Start, Document, Mapping, Scalar, Sequence = classes
    try:
        depth = aliases = events = documents = 0
        for event in factory().parse(text):
            events += 1
            if isinstance(event, Document):
                documents += 1
                if event.version not in (None, (1, 2)):
                    raise ProvisioningError("okf_yaml_version_invalid")
            if isinstance(event, Start):
                depth += 1
            if isinstance(event, End):
                depth -= 1
            if isinstance(event, Alias):
                aliases += 1
            # Explicit native timestamps are the OKF §5 compatibility exception
            # to core tags. Plain dates stay strings, never implicit coercions.
            if getattr(event, "tag", None) not in (None, *CORE_TAGS, TAG + "timestamp"):
                raise ProvisioningError("okf_yaml_tag_denied")
            if (depth > MAX_YAML_DEPTH or aliases > MAX_YAML_ALIASES
                    or events > MAX_YAML_EVENTS):
                raise ProvisioningError("okf_yaml_limit_exceeded")
        if documents != 1:
            raise ProvisioningError("okf_yaml_mapping_required")
        root = factory().compose(text)
        active = set()
        visited = 0

        def walk(node, level=0):
            nonlocal visited
            visited += 1
            if level > MAX_YAML_DEPTH or visited > MAX_YAML_EVENTS:
                raise ProvisioningError("okf_yaml_limit_exceeded")
            if id(node) in active:
                raise ProvisioningError("okf_yaml_cycle_denied")
            if node.tag not in CORE_TAGS | {TAG + "timestamp"}:
                raise ProvisioningError("okf_yaml_tag_denied")
            if (isinstance(node, Scalar) and node.tag in CORE_SCALARS
                    and CORE_SCALARS[node.tag].fullmatch(node.value) is None):
                raise ProvisioningError("okf_yaml_scalar_invalid")
            active.add(id(node))
            if isinstance(node, Mapping):
                for key, value in node.value:
                    walk(key, level + 1)
                    walk(value, level + 1)
            elif isinstance(node, Sequence):
                for item in node.value:
                    walk(item, level + 1)
            elif not isinstance(node, Scalar):
                raise ProvisioningError("okf_yaml_node_invalid")
            active.remove(id(node))

        if not isinstance(root, Mapping):
            raise ProvisioningError("okf_yaml_mapping_required")
        walk(root)
        result = factory().load(text)
        if type(result) is not dict:
            raise ProvisioningError("okf_yaml_mapping_required")
        return result
    except ProvisioningError:
        raise
    except Exception:
        # Parser diagnostics can contain paths, YAML values and source snippets.
        raise ProvisioningError("okf_frontmatter_invalid") from None


def concept(content):
    text = frontmatter(content)
    if text is None:
        return None, "no_frontmatter"
    metadata = load_mapping(text)
    kind = metadata.get("type")
    if kind is None or kind == "" or kind == [] or (
            isinstance(kind, str) and not kind.strip()):
        return None, "missing_type"
    if not isinstance(kind, str):
        raise ProvisioningError("okf_type_invalid")
    return metadata, None
