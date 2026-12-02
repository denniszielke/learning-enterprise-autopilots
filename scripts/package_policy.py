"""Offline policy checks and metadata-only inspection, never install approval."""

from __future__ import annotations

import argparse
import configparser
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import tomllib
import urllib.error
import urllib.request
from urllib.parse import urlsplit


FEEDS = {
    "python": "https://packagefeedproxy.microsoft.io/pypi/simple",
    "npm": "https://packagefeedproxy.microsoft.io/npm/",
}
CUTOFF = datetime(2026, 11, 19, tzinfo=timezone.utc)
ROOT = Path(__file__).resolve().parents[1]
TIMESTAMP = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})"
)
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
SIMPLE_MEDIA_TYPES = {"application/vnd.pypi.simple.v1+json", "text/html"}
MAX_METADATA_BYTES = 32 * 1024 * 1024


class PolicyError(Exception):
    """Only fixed, non-sensitive reason codes may cross the CLI boundary."""


class SafeParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise PolicyError("cli_arguments_invalid")


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise PolicyError(reason)


def exact_keys(value: object, keys: set[str], reason: str) -> dict:
    require(type(value) is dict and set(value) == keys, reason)
    return value


def validate_publication(timestamp: object, yanked: object) -> None:
    """Check a publication assertion, not its authenticity."""
    require(type(yanked) is bool and yanked is False, "yanked_or_unverifiable")
    require(
        type(timestamp) is str and TIMESTAMP.fullmatch(timestamp) is not None,
        "publication_missing_or_ambiguous",
    )
    # RFC 3339 -00:00 means an unknown local offset, not verified UTC.
    require(not timestamp.endswith("-00:00"), "publication_missing_or_ambiguous")
    if not timestamp.endswith("Z"):
        require(int(timestamp[-5:-3]) <= 23 and int(timestamp[-2:]) <= 59,
                "publication_missing_or_ambiguous")
    try:
        instant = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        require(instant.utcoffset() is not None, "publication_missing_or_ambiguous")
        instant = instant.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise PolicyError("publication_missing_or_ambiguous") from None
    require(instant < CUTOFF, "publication_after_cutoff")


def validate_url(url: object, ecosystem: str) -> None:
    require(ecosystem in FEEDS, "ecosystem_unsupported")
    require(type(url) is str, "provenance_url_invalid")
    # Ban percent encoding rather than attempt to guess each server's decoding.
    require(
        url.startswith("https://")
        and not any(char.isspace() or ord(char) < 32 or ord(char) >= 127 for char in url)
        and not any(char in url for char in "%\\?#"),
        "provenance_url_invalid",
    )
    try:
        parsed = urlsplit(url)
        approved = urlsplit(FEEDS[ecosystem])
        require(
            parsed.scheme == "https"
            and parsed.netloc == approved.netloc
            and parsed.username is None
            and parsed.password is None,
            "provenance_feed_unapproved",
        )
        prefix = approved.path.rstrip("/")
        require(
            (parsed.path == prefix or parsed.path.startswith(prefix + "/"))
            and all(part not in {".", ".."} for part in parsed.path.split("/"))
            and "//" not in parsed.path,
            "provenance_feed_unapproved",
        )
    except ValueError:
        raise PolicyError("provenance_url_invalid") from None


def validate_provenance(value: object, ecosystem: str) -> None:
    record = exact_keys(value, {"url", "redirects"}, "provenance_schema_invalid")
    validate_url(record["url"], ecosystem)
    require(type(record["redirects"]) is list, "provenance_schema_invalid")
    for hop in record["redirects"]:
        validate_url(hop, ecosystem)


class NoFeedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Inspection never follows even an approved redirect; no artifact requests.
        return None


def inspect_python_feed(package: str, media_type: str) -> dict:
    """Acquire Simple metadata only; availability is not dependency admission."""
    require(type(package) is str and TOKEN.fullmatch(package) is not None,
            "inspection_package_invalid")
    require(type(media_type) is str and media_type in SIMPLE_MEDIA_TYPES,
            "inspection_media_type_unsupported")
    name = re.sub(r"[-_.]+", "-", package).lower()
    url = f"{FEEDS['python']}/{name}/"
    validate_url(url, "python")
    request = urllib.request.Request(url, headers={"Accept": media_type})
    opener = urllib.request.build_opener(NoFeedRedirect())
    try:
        with opener.open(request, timeout=20) as response:
            require(response.geturl() == url, "inspection_redirect_denied")
            require(response.status == 200, "inspection_status_unavailable")
            content_type = response.headers.get("Content-Type", "")
            require(content_type.split(";", 1)[0].strip().lower() == media_type,
                    "inspection_media_type_mismatch")
            body = response.read(MAX_METADATA_BYTES + 1)
            require(len(body) <= MAX_METADATA_BYTES, "inspection_metadata_too_large")
            return {
                "url": url, "status": response.status, "content_type": content_type,
                "http_date": response.headers.get("Date"), "body": body,
                "install_approved": False,
            }
    except urllib.error.HTTPError as error:
        reason = ("inspection_redirect_denied" if 300 <= error.code < 400
                  else "inspection_http_unavailable")
        error.close()
        raise PolicyError(reason) from None
    except (urllib.error.URLError, OSError, TimeoutError):
        raise PolicyError("inspection_feed_unavailable") from None


def validate_evidence(value: object) -> int:
    """Validate claimed graph fragments; return node count, NOT admission."""
    graph = exact_keys(value, {"schema_version", "roots", "nodes"}, "evidence_schema_invalid")
    require(type(graph["schema_version"]) is int and graph["schema_version"] == 1,
            "evidence_schema_invalid")
    require(type(graph["roots"]) is list and type(graph["nodes"]) is list,
            "evidence_schema_invalid")
    require(all(type(root) is str for root in graph["roots"]), "graph_schema_invalid")
    require(len(set(graph["roots"])) == len(graph["roots"]), "graph_duplicate")
    nodes = {}
    for node in graph["nodes"]:
        node = exact_keys(
            node, {"id", "ecosystem", "name", "version", "dependencies", "publication", "artifacts"},
            "node_schema_invalid",
        )
        ecosystem = node["ecosystem"]
        require(type(ecosystem) is str and ecosystem in FEEDS, "ecosystem_unsupported")
        require(
            type(node["name"]) is str and TOKEN.fullmatch(node["name"]) is not None
            and type(node["version"]) is str and TOKEN.fullmatch(node["version"]) is not None,
            "selection_spec_unsupported",
        )
        expected_id = f"{ecosystem}:{node['name']}=={node['version']}"
        require(type(node["id"]) is str and node["id"] == expected_id, "node_identity_invalid")
        require(expected_id not in nodes, "graph_duplicate")
        dependencies = node["dependencies"]
        require(type(dependencies) is list and all(type(dep) is str for dep in dependencies),
                "graph_schema_invalid")
        require(len(set(dependencies)) == len(dependencies), "graph_duplicate")
        publication = exact_keys(
            node["publication"], {"timestamp", "yanked", "metadata"}, "publication_schema_invalid"
        )
        validate_publication(publication["timestamp"], publication["yanked"])
        validate_provenance(publication["metadata"], ecosystem)
        require(type(node["artifacts"]) is list and bool(node["artifacts"]),
                "artifact_evidence_missing")
        for artifact in node["artifacts"]:
            artifact = exact_keys(
                artifact, {"timestamp", "yanked", "provenance"}, "artifact_schema_invalid"
            )
            validate_publication(artifact["timestamp"], artifact["yanked"])
            validate_provenance(artifact["provenance"], ecosystem)
        nodes[expected_id] = dependencies
    require(all(root in nodes for root in graph["roots"]), "graph_missing_node")
    require(all(dep in nodes for deps in nodes.values() for dep in deps), "graph_missing_node")
    reachable = set()
    pending = list(graph["roots"])
    while pending:
        current = pending.pop()
        if current not in reachable:
            reachable.add(current)
            pending.extend(nodes[current])
    require(reachable == set(nodes), "graph_unreachable_node")
    return len(nodes)


def read_text(path: Path) -> str:
    require(not path.is_symlink(), "input_symlink_unsupported")
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        raise PolicyError("input_missing_or_unreadable") from None


def validate_manifest(root: Path) -> tuple[str, ...]:
    try:
        manifest = tomllib.loads(read_text(root / "pyproject.toml"))
    except tomllib.TOMLDecodeError:
        raise PolicyError("manifest_invalid") from None
    exact_keys(manifest, {"project"}, "manifest_selection_unsupported")
    project = exact_keys(
        manifest["project"],
        {"name", "version", "description", "requires-python", "dependencies"},
        "manifest_selection_unsupported",
    )
    require(
        all(type(project[key]) is str and project[key] for key in ("name", "version", "description"))
        and project["requires-python"] == ">=3.11",
        "manifest_invalid",
    )
    dependencies = project["dependencies"]
    require(type(dependencies) is list, "manifest_dependencies_denied")
    # Declaration is not resolution/admission. No URL/path/extras/marker bypasses.
    require(all(type(value) is str and re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]*(?:==|>=)[0-9]+(?:\.[0-9]+)*(?:[ab][0-9]+)?", value)
        for value in dependencies), "manifest_dependencies_denied")
    require(len(dependencies) == len(set(dependencies)), "manifest_dependencies_denied")
    require(
        all(not line.strip() or line.lstrip().startswith("#")
            for line in read_text(root / "constraints.txt").splitlines()),
        "constraints_selections_denied",
    )
    # Unknown dependency selectors are not silently interpreted as an empty graph.
    selectors = {
        "setup.py", "setup.cfg", "Pipfile", "Pipfile.lock", "poetry.lock", "poetry.toml",
        "uv.lock", "uv.toml", "pdm.lock", "pdm.toml", "package.json", "package-lock.json",
        "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "environment.yml",
        "environment.yaml", "pixi.toml", "pixi.lock",
    }
    require(not any((root / name).exists() or (root / name).is_symlink() for name in selectors)
            and not any(root.glob("requirements*.txt")),
            "dependency_selector_unsupported")
    return tuple(dependencies)


def validate_configs(root: Path) -> None:
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(read_text(root / "pip.conf"))
    except configparser.Error:
        raise PolicyError("pip_config_invalid") from None
    require(
        not parser.defaults() and parser.sections() == ["global"]
        and dict(parser["global"]) == {
            "index-url": FEEDS["python"], "extra-index-url": "", "find-links": "",
        },
        "pip_config_unapproved",
    )
    lines = [
        line.strip() for line in read_text(root / ".npmrc").splitlines()
        if line.strip() and not line.lstrip().startswith(("#", ";"))
    ]
    require(lines == [f"registry={FEEDS['npm']}"], "npm_config_unapproved")


def reject_duplicate_keys(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        require(key not in result, "evidence_duplicate_key")
        result[key] = value
    return result


def load_evidence(path: Path) -> object:
    try:
        return json.loads(read_text(path), object_pairs_hook=reject_duplicate_keys)
    except (ValueError, RecursionError):
        raise PolicyError("evidence_json_invalid") from None


def check_repository(root: Path = ROOT, evidence: Path | None = None) -> dict:
    """Validate declarations; no untrusted graph can establish acquisition."""
    try:
        require(not root.is_symlink(), "input_symlink_unsupported")
        declarations = validate_manifest(root)
        validate_configs(root)
        count = validate_evidence(load_evidence(evidence)) if evidence is not None else 0
        require(count == 0, "acquisition_unverified")
        if declarations:
            return {"approved": False, "mode": "offline",
                    "reason": "dependencies_declared_acquisition_unverified",
                    "declarations_valid": True, "required_dependencies": list(declarations),
                    "install_approved": False}
    except PolicyError as error:
        return {"approved": False, "mode": "offline", "reason": str(error),
                "install_approved": False}
    except (ValueError, TypeError, RecursionError, OSError):
        return {"approved": False, "mode": "offline", "reason": "input_invalid",
                "install_approved": False}
    return {"approved": True, "mode": "offline", "reason": "zero_dependency_repository",
            "install_approved": False}


def main(argv: list[str] | None = None) -> int:
    parser = SafeParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Supported repository root")
    parser.add_argument("--evidence", type=Path, help="Untrusted graph assertions (never install approval)")
    try:
        args = parser.parse_args(argv)
        result = check_repository(args.root, args.evidence)
    except PolicyError:
        result = {"approved": False, "mode": "offline", "reason": "cli_arguments_invalid",
                  "install_approved": False}
    print(json.dumps(result, sort_keys=True))
    return 0 if result["approved"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
