"""Validate this fictional producer's JSON/YAML-subset encoding, not arbitrary YAML.

No runtime parser, package admission, import, graph extraction or cloud operation.
"""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path, PurePosixPath
import re
import statistics
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
RESERVED = {"index.md", "log.md"}
LINK = re.compile(r"(?<!!)\[([^\]\n]+)\]\(([^)\n]+)\)")
FOOTNOTE = re.compile(r"\[\^([^\]\n]+)\]")
DEFINITION = re.compile(r"^\[\^([^\]\n]+)\]:", re.M)
WORD = re.compile(r"\b\w+(?:[-’']\w+)*\b")


def canonical_types():
    ontology = json.loads((ROOT / "config/ontology.json").read_text(encoding="utf-8"))
    return {item["@id"].split(":")[-1] for item in ontology["@graph"]
            if item.get("@type") == "owl:Class"}


def _unique_mapping(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("non-JSON numeric constant")


def split_concept(text):
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        raise ValueError("exact leading delimiter required")
    end = next((n for n, line in enumerate(lines[1:], 1)
                if line.rstrip("\r\n") == "---"), None)
    if end is None:
        raise ValueError("closing delimiter missing")
    frontmatter = "".join(lines[1:end])
    if len(frontmatter.encode("utf-8")) > 32 * 1024:
        raise ValueError("frontmatter exceeds 32 KiB")
    metadata = json.loads(frontmatter, object_pairs_hook=_unique_mapping,
                          parse_constant=_reject_constant)
    if not isinstance(metadata, dict):
        raise ValueError("JSON mapping required")

    def depth(value, level=0):
        if level > 32:
            raise ValueError("metadata nesting exceeds consumer bound")
        if isinstance(value, dict):
            for child in value.values():
                depth(child, level + 1)
        elif isinstance(value, list):
            for child in value:
                depth(child, level + 1)

    depth(metadata)
    return metadata, "".join(lines[end + 1:])


def substantive(text):
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"^#{1,6} .*$", "", text, flags=re.M)
    text = re.sub(r"^\[\^[^\]]+\]:.*$", "", text, flags=re.M)
    text = LINK.sub(lambda match: match[1], text)
    return FOOTNOTE.sub("", text)


def read_bundle(folder):
    folder = Path(folder).absolute()
    if folder.is_symlink() or folder.resolve() != folder:
        raise ValueError("bundle root or ancestor is a symlink")
    if not folder.is_dir():
        raise ValueError("bundle directory missing")
    documents = {}
    for path in sorted(folder.rglob("*")):
        relative = path.relative_to(folder).as_posix()
        if path.is_symlink():
            raise ValueError(f"{relative}: symlink forbidden")
        if any(part.startswith(".") for part in path.relative_to(folder).parts):
            raise ValueError(f"{relative}: hidden entry forbidden")
        if path.is_dir():
            continue
        if not path.is_file() or path.suffix != ".md":
            raise ValueError(f"{relative}: only regular .md files allowed")
        if len(relative) > 1024 or len(path.relative_to(folder).parts) > 17:
            raise ValueError(f"{relative}: consumer path limit exceeded")
        if re.search(r"secret|credential|password|token|private[-_]?key", path.name, re.I):
            raise ValueError(f"{relative}: excluded by consumer filename filter")
        if path.stat().st_size > 64 * 1024:
            raise ValueError(f"{relative}: file exceeds 64 KiB")
        documents[relative] = path.read_text(encoding="utf-8")
    if len(documents) > 10000:
        raise ValueError("consumer entry limit exceeded")
    return documents


def validate_documents(documents, types=None):
    """Inspect actual artifact texts; mutation tests use in-memory source snapshots."""
    types = canonical_types() if types is None else types
    errors, concepts, metadata_by_path, words, sections = [], {}, {}, {}, {}
    ids, paragraphs = {}, defaultdict(set)
    total_bytes = sum(len(text.encode("utf-8")) for text in documents.values())

    def fail(path, message):
        errors.append(f"{path}: {message}")

    try:
        index_metadata, _ = split_concept(documents.get("index.md", ""))
        if (index_metadata.get("okf_version") != "0.3"
                or index_metadata.get("x-contoso-fictional") is not True):
            fail("index.md", "fictional OKF 0.3 bundle metadata required")
    except (ValueError, RecursionError) as error:
        fail("index.md", f"malformed bundle metadata: {error}")

    for path, text in documents.items():
        if "\x00" in text or len(text.encode("utf-8")) > 64 * 1024:
            fail(path, "invalid content or file exceeds 64 KiB")
        if PurePosixPath(path).name in RESERVED:
            continue
        try:
            metadata, body = split_concept(text)
        except (ValueError, RecursionError) as error:
            fail(path, f"malformed concept: {error}")
            continue
        metadata_by_path[path] = metadata
        concepts[path] = body
        kind = metadata.get("type")
        if not isinstance(kind, str) or kind not in types:
            fail(path, "nonempty canonical type required")
        if metadata.get("x-contoso-fictional") is not True:
            fail(path, "fictional marker required")
        title = metadata.get("title")
        if (not isinstance(title, str) or not title.strip() or len(title) > 512
                or any(ord(char) < 32 or ord(char) == 127 for char in title)):
            fail(path, "canonical title invalid")
        identity = metadata.get("x-contoso-id")
        if identity != str(PurePosixPath(path).with_suffix("")):
            fail(path, "canonical ID must match OKF concept path")
        if not isinstance(identity, str) or identity in ids:
            fail(path, "duplicate or missing canonical ID")
        else:
            ids[identity] = path
        if any(key in metadata for key in
               ("verified", "attester", "executor", "tenant", "scope", "grant",
                "source_sha256", "trust")):
            fail(path, "forged evidence, executor or scope metadata forbidden")
        if "Contoso" not in body:
            fail(path, "body must explicitly name Contoso")
        words[path] = len(WORD.findall(substantive(body)))
        if words[path] < 220:
            fail(path, f"substantive body too short ({words[path]} words)")
        chunks = re.split(r"^## +[^\n]+\n", body, flags=re.M)[1:]
        sections[path] = sum(len(WORD.findall(substantive(chunk))) >= 30
                             for chunk in chunks)
        if sections[path] < 3:
            fail(path, "at least three meaningful sections required")
        for paragraph in re.split(r"\n\s*\n", body):
            if len(WORD.findall(substantive(paragraph))) >= 30:
                paragraphs[" ".join(paragraph.split())].add(path)
        if re.search(r"!\[|https?://|<script\b|javascript:", body, re.I):
            fail(path, "live URL, image or executable content forbidden")

    count = len(concepts)
    if not 50 <= count <= 500:
        fail("bundle", f"concept count {count} outside 50..500")
    if total_bytes > 8 * 1024 * 1024:
        fail("bundle", "content exceeds 8 MiB")
    used_types = {meta["type"] for meta in metadata_by_path.values()
                  if isinstance(meta.get("type"), str)}
    if missing := types - used_types:
        fail("bundle", f"canonical types missing: {', '.join(sorted(missing))}")
    for paths in paragraphs.values():
        if len(paths) > 1:
            fail("bundle", f"repeated substantive paragraph: {', '.join(sorted(paths))}")

    unresolved = 0

    def target(origin, reference):
        nonlocal unresolved
        if not isinstance(reference, str):
            fail(origin, "link/source target must be a string")
            unresolved += 1
            return None
        try:
            url = urlsplit(reference)
        except ValueError:
            fail(origin, f"malformed link/source target {reference}")
            unresolved += 1
            return None
        decoded = unquote(url.path)
        parts = PurePosixPath(decoded).parts
        if (url.scheme or url.netloc or url.query or not decoded or decoded.startswith("/")
                or "\\" in decoded or ".." in parts):
            fail(origin, f"unsafe link/source target {reference}")
            unresolved += 1
            return None
        result = (PurePosixPath(origin).parent / decoded).as_posix()
        if result not in documents:
            fail(origin, f"unresolved target {reference}")
            unresolved += 1
            return None
        if url.fragment:
            headings = re.findall(r"^#{1,6} (.+)$", documents[result], re.M)
            anchors = {re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-")
                       for heading in headings}
            if unquote(url.fragment) not in anchors:
                fail(origin, f"unresolved anchor {reference}")
                unresolved += 1
        return result

    graph = {path: set() for path in concepts}
    link_counts, kind_counts = {}, {}
    index_targets = set()
    for path, text in documents.items():
        body = concepts.get(path, text)
        body_targets = set()
        for label, reference in LINK.findall(body):
            resolved = target(path, reference)
            if resolved is None:
                continue
            body_targets.add(resolved)
            if resolved in metadata_by_path:
                if label != metadata_by_path[resolved].get("title"):
                    fail(path, f"display name {label!r} mismatches {resolved}")
                if path == "index.md":
                    index_targets.add(resolved)
                if path in concepts and path != resolved:
                    graph[path].add(resolved)
        if path not in concepts:
            continue
        metadata = metadata_by_path[path]
        links = graph[path]
        link_counts[path] = len(links)
        kind_counts[path] = len({metadata_by_path[p]["type"] for p in links
                                if isinstance(metadata_by_path[p].get("type"), str)})
        if len(links) < 2:
            fail(path, "fewer than two distinct other entity body references")
        if kind_counts[path] < 2:
            fail(path, "body references must span multiple entity kinds")
        definitions = DEFINITION.findall(body)
        if len(definitions) != len(set(definitions)):
            fail(path, "duplicate source-footnote definition")
        uses = FOOTNOTE.findall(DEFINITION.sub("", body))
        for label in set(uses) - set(definitions):
            fail(path, f"undefined source-footnote {label}")
        sources = metadata.get("sources", [])
        if not isinstance(sources, list):
            fail(path, "sources must be an array")
            sources = []
        source_ids = set()
        for source in sources:
            if not isinstance(source, dict):
                fail(path, "source must be a mapping")
                continue
            source_id = source.get("id")
            if source_id is not None and (not isinstance(source_id, str) or not source_id):
                fail(path, "source ID must be a nonempty string")
                continue
            if source_id in source_ids:
                fail(path, "duplicate source ID")
            source_ids.add(source_id)
            resolved = target(path, source.get("resource"))
            if resolved is not None and resolved not in body_targets:
                fail(path, "metadata source absent from body links")
            if source_id in definitions and resolved is not None:
                definition = re.search(
                    rf"^\[\^{re.escape(source_id)}\]:([^\n]*)", body, re.M)[1]
                definition_targets = {target(path, ref) for _, ref in LINK.findall(definition)}
                if resolved not in definition_targets:
                    fail(path, f"source-footnote target disagrees with metadata {source_id}")
        for label in set(uses) - source_ids:
            fail(path, f"source-footnote lacks metadata source {label}")
        references = metadata.get("x-contoso-references", [])
        if not isinstance(references, list):
            fail(path, "structured references must be an array")
            references = []
        for reference in references:
            if not isinstance(reference, dict):
                fail(path, "structured reference must be a mapping")
                continue
            resolved = target(path, reference.get("resource"))
            if resolved in metadata_by_path:
                expected = metadata_by_path[resolved]
                if (reference.get("id") != expected.get("x-contoso-id")
                        or reference.get("title") != expected.get("title")
                        or resolved not in body_targets):
                    fail(path, "structured reference disagrees with body/entity")

    if index_targets != set(concepts):
        fail("index.md", "navigation does not link every concept")
    adjacency = {path: set(edges) for path, edges in graph.items()}
    for path, edges in graph.items():
        for other in edges:
            adjacency[other].add(path)
    seen, pending = set(), list(concepts)[:1]
    while pending:
        path = pending.pop()
        if path not in seen:
            seen.add(path)
            pending.extend(adjacency[path] - seen)
    if seen != set(concepts):
        fail("bundle", "crosslink graph is not weakly connected")
    report = {
        "status": "failed" if errors else "valid_producer_encoding",
        "concepts": count,
        "type_counts": dict(sorted(Counter(m["type"] for m in metadata_by_path.values()
                                          if isinstance(m.get("type"), str)).items())),
        "body_words": {"minimum": min(words.values(), default=0),
                       "median": statistics.median(words.values()) if words else 0,
                       "maximum": max(words.values(), default=0)},
        "minimum_other_entity_links": min(link_counts.values(), default=0),
        "minimum_referenced_entity_kinds": min(kind_counts.values(), default=0),
        "directed_links": sum(link_counts.values()),
        "minimum_meaningful_sections": min(sections.values(), default=0),
        "connected_concepts": len(seen),
        "unresolved_targets": unresolved,
        "total_bytes": total_bytes,
        "maximum_file_bytes": max((len(text.encode("utf-8"))
                                   for text in documents.values()), default=0),
        "maximum_concept_characters": max((len(documents[path])
                                          for path in concepts), default=0),
        "errors": errors,
    }
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=ROOT / "data/contoso-okf")
    args = parser.parse_args(argv)
    try:
        report = validate_documents(read_bundle(args.folder))
    except (OSError, ValueError) as error:
        report = {"status": "failed", "errors": [str(error)]}
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return int(report["status"] == "failed")


if __name__ == "__main__":
    raise SystemExit(main())
