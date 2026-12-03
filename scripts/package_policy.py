"""Validate repository package pins, approved feeds, and publication dates."""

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
ARTIFACT_PREFIXES = {
    "python": (
        "https://ms-feed-25.pkgs.visualstudio.com/"
        "6f084628-a36d-42cb-934d-057357e379dc/_packaging/"
        "49d7402f-07bb-4b18-a9ce-086e6e98a554/pypi/download/"
    ),
}
CUTOFF = datetime(2026, 11, 20, tzinfo=timezone.utc)
ROOT = Path(__file__).resolve().parents[1]
PIN = re.compile(
    r"(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)"
    r"==(?P<version>[A-Za-z0-9][A-Za-z0-9.!+_-]*)"
)
TIMESTAMP = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})"
)
MAX_METADATA_BYTES = 32 * 1024 * 1024


class PolicyError(Exception):
    """Only fixed, non-sensitive reason codes may cross the CLI boundary."""


class SafeParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise PolicyError("cli_arguments_invalid")


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise PolicyError(reason)


def read_text(path: Path) -> str:
    require(not path.is_symlink(), "input_symlink_unsupported")
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        raise PolicyError("input_missing_or_unreadable") from None


def parse_pin(value: object) -> tuple[str, str]:
    require(type(value) is str, "dependency_pin_invalid")
    match = PIN.fullmatch(value)
    require(match is not None, "dependency_pin_invalid")
    return match["name"], match["version"]


def normalize_name(value: str) -> str:
    return re.sub(r"[-_.]+", "-", value).lower()


def normalize_filename_name(value: str) -> str:
    return re.sub(r"[-_.]+", "_", value).lower()


def validate_publication(timestamp: object) -> datetime:
    require(
        type(timestamp) is str and TIMESTAMP.fullmatch(timestamp) is not None,
        "publication_missing_or_ambiguous",
    )
    require(not timestamp.endswith("-00:00"), "publication_missing_or_ambiguous")
    try:
        instant = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        require(instant.utcoffset() is not None, "publication_missing_or_ambiguous")
        instant = instant.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise PolicyError("publication_missing_or_ambiguous") from None
    require(instant < CUTOFF, "publication_after_cutoff")
    return instant


def publication_candidate(timestamp: object) -> datetime | None:
    if type(timestamp) is not str or TIMESTAMP.fullmatch(timestamp) is None:
        return None
    if timestamp.endswith("-00:00"):
        return None
    try:
        instant = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if instant.utcoffset() is None:
            return None
        return instant.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None


def validate_url(url: object, ecosystem: str, allow_artifacts: bool = False) -> None:
    require(type(url) is str and ecosystem in FEEDS, "provenance_url_invalid")
    try:
        parsed = urlsplit(url)
        approved = urlsplit(FEEDS[ecosystem])
    except ValueError:
        raise PolicyError("provenance_url_invalid") from None
    on_index = (
        parsed.scheme == approved.scheme
        and parsed.netloc == approved.netloc
        and (
            parsed.path == approved.path.rstrip("/")
            or parsed.path.startswith(approved.path.rstrip("/") + "/")
        )
    )
    on_artifact_prefix = False
    if allow_artifacts and ecosystem in ARTIFACT_PREFIXES:
        expected = urlsplit(ARTIFACT_PREFIXES[ecosystem])
        on_artifact_prefix = (
            parsed.scheme == expected.scheme
            and parsed.netloc == expected.netloc
            and parsed.path.startswith(expected.path)
        )
    require(
        parsed.username is None
        and parsed.password is None
        and parsed.query == ""
        and parsed.fragment == ""
        and (on_index or on_artifact_prefix),
        "provenance_feed_unapproved",
    )


def validate_configs(root: Path) -> None:
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(read_text(root / "pip.conf"))
    except configparser.Error:
        raise PolicyError("pip_config_unapproved") from None
    require(
        not parser.defaults()
        and parser.sections() == ["global"]
        and dict(parser["global"])
        == {
            "index-url": FEEDS["python"],
            "extra-index-url": "",
            "find-links": "",
        },
        "pip_config_unapproved",
    )
    lines = [
        line.strip()
        for line in read_text(root / ".npmrc").splitlines()
        if line.strip() and not line.lstrip().startswith(("#", ";"))
    ]
    require(lines == [f"registry={FEEDS['npm']}"], "npm_config_unapproved")


def validate_manifest(root: Path) -> tuple[str, ...]:
    try:
        manifest = tomllib.loads(read_text(root / "pyproject.toml"))
        dependencies = manifest["project"]["dependencies"]
    except (tomllib.TOMLDecodeError, KeyError, TypeError):
        raise PolicyError("manifest_dependencies_denied") from None
    require(type(dependencies) is list, "manifest_dependencies_denied")
    for dependency in dependencies:
        parse_pin(dependency)
    requirements = tuple(
        line.strip()
        for line in read_text(root / "requirements.txt").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    )
    for dependency in requirements:
        parse_pin(dependency)
    require(tuple(dependencies) == requirements, "dependency_manifests_mismatch")
    require(
        len({normalize_name(parse_pin(item)[0]) for item in requirements})
        == len(requirements),
        "dependency_duplicate",
    )
    return requirements


class NoFeedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def inspect_python_feed(package: str) -> dict:
    require(
        type(package) is str
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", package) is not None,
        "inspection_package_invalid",
    )
    url = f"{FEEDS['python']}/{normalize_name(package)}/"
    validate_url(url, "python")
    request = urllib.request.Request(
        url, headers={"Accept": "application/vnd.pypi.simple.v1+json"}
    )
    try:
        with urllib.request.build_opener(NoFeedRedirect()).open(
            request, timeout=20
        ) as response:
            require(response.geturl() == url, "inspection_redirect_denied")
            require(response.status == 200, "inspection_feed_unavailable")
            body = response.read(MAX_METADATA_BYTES + 1)
            require(len(body) <= MAX_METADATA_BYTES, "inspection_metadata_too_large")
        try:
            metadata = json.loads(body)
        except (ValueError, RecursionError):
            raise PolicyError("inspection_metadata_invalid") from None
        require(type(metadata) is dict and type(metadata.get("files")) is list,
                "inspection_metadata_invalid")
        return metadata
    except urllib.error.HTTPError as error:
        error.close()
        raise PolicyError("inspection_feed_unavailable") from None
    except (urllib.error.URLError, OSError, TimeoutError):
        raise PolicyError("inspection_feed_unavailable") from None


def filename_matches(filename: object, package: str, version: str) -> bool:
    if type(filename) is not str:
        return False
    normalized = normalize_filename_name(package)
    if filename.endswith(".whl"):
        fields = filename.split("-")
        return (
            len(fields) >= 5
            and normalize_filename_name(fields[0]) == normalized
            and fields[1] == version
        )
    stem = filename
    for suffix in (".tar.gz", ".tar.bz2", ".zip"):
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)]
            break
    else:
        return False
    marker = "-" + version
    return (
        stem.endswith(marker)
        and normalize_filename_name(stem[: -len(marker)]) == normalized
    )


def validate_selected_version(
    dependency: str, metadata: dict
) -> dict[str, str]:
    package, version = parse_pin(dependency)
    files = metadata.get("files")
    require(type(files) is list, "inspection_metadata_invalid")
    matches = [
        item
        for item in files
        if type(item) is dict
        and filename_matches(item.get("filename"), package, version)
    ]
    require(bool(matches), "publication_version_missing")
    publications = [
        instant
        for item in matches
        if (instant := publication_candidate(item.get("upload-time"))) is not None
    ]
    require(bool(publications), "publication_missing_or_ambiguous")
    created = min(publications)
    require(created < CUTOFF, "publication_after_cutoff")
    for item in matches:
        validate_url(item.get("url"), "python", allow_artifacts=True)
    return {
        "dependency": dependency,
        "published": created.isoformat().replace("+00:00", "Z"),
    }


def validate_versions(
    dependencies: tuple[str, ...], metadata_loader=inspect_python_feed
) -> list[dict[str, str]]:
    selected = []
    for dependency in dependencies:
        package, _ = parse_pin(dependency)
        selected.append(validate_selected_version(dependency, metadata_loader(package)))
    return selected


def failure(reason: str) -> dict:
    return {"approved": False, "reason": reason, "install_approved": False}


def check_repository(root: Path = ROOT, metadata_loader=inspect_python_feed) -> dict:
    try:
        require(not root.is_symlink(), "input_symlink_unsupported")
        dependencies = validate_manifest(root)
        validate_configs(root)
        publications = validate_versions(dependencies, metadata_loader)
    except PolicyError as error:
        return failure(str(error))
    except (ValueError, TypeError, RecursionError, OSError):
        return failure("input_invalid")
    return {
        "approved": True,
        "reason": "dependencies_feed_approved",
        "required_dependencies": list(dependencies),
        "publications": publications,
        "install_approved": True,
    }


def main(argv: list[str] | None = None) -> int:
    parser = SafeParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    try:
        result = check_repository(parser.parse_args(argv).root)
    except PolicyError:
        result = failure("cli_arguments_invalid")
    print(json.dumps(result, sort_keys=True))
    return 0 if result["approved"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
