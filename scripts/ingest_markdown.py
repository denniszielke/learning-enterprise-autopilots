"""Prepare scoped Markdown/OKF shared documents; YAML and live SDKs require admission."""

import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat

from scripts.deployment_auth import ProvisioningError
from scripts.deployment_sdk import call, require_admission, session
from scripts.provision_search import validate_endpoint
from src.program_coordinator.foundry import AgentError, identifier
from src.program_coordinator.shared_documents import (
    FIELDS, KINDS, definition as _definition, confirm_schema as _confirm_schema,
    valid_document_type,
)


MAX_FILE_BYTES = 64 * 1024
MAX_TOTAL_BYTES = 8 * 1024 * 1024
MAX_DOCUMENTS = 500
MAX_ENTRIES = 10000
BATCH_SIZE = 50


def definition(index):
    return _definition(index, ProvisioningError)


def confirm_schema(model, expected):
    return _confirm_schema(model, expected, ProvisioningError)


def index_model(sdk, schema):
    return sdk.SearchIndex(name=schema["name"], fields=[
        sdk.SearchField(hidden=False, **{key: value for key, value in field.items()
                                        if key != "retrievable"})
        for field in schema["fields"]])


async def ensure_index(schema, context, *, create_index=False):
    existing = await call(lambda: context.search.get_index(schema["name"]),
                          context.deadline, missing=True)
    if existing is not None:
        confirm_schema(existing, schema)
        return "existing"
    if not create_index:
        raise ProvisioningError("shared_document_index_missing")
    try:
        created = await call(
            lambda: context.search.create_index(index_model(context.sdk, schema)),
            context.deadline, mutation=True)
    except ProvisioningError as error:
        if error.status not in {409, 412}:
            raise
        # A concurrent creator may have won. Read and validate; never upsert or retry.
        confirm_schema(await call(lambda: context.search.get_index(schema["name"]),
                                  context.deadline), schema)
        return "existing_after_create_conflict"
    confirm_schema(created, schema)
    confirm_schema(await call(lambda: context.search.get_index(schema["name"]),
                              context.deadline), schema)
    return "created"


def _root_fd(folder):
    if not all(hasattr(os, flag) for flag in ("O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK")):
        raise ProvisioningError("input_platform_unsupported")
    path = Path(folder)
    if ".." in path.parts:
        raise ProvisioningError("input_root_invalid")
    path = path.absolute()
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.parts[1:]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def prepare(folder, *, index, tenant, owner, program, corpus, document_type=None,
            recursive=False, format="markdown"):
    """One document per file, no extraction, embeddings, executable parsing or local state."""
    schema = definition(index)
    try:
        scope = {key: identifier(value) for key, value in
                 (("tenant", tenant), ("owner", owner), ("program", program), ("corpus", corpus))}
    except AgentError:
        raise ProvisioningError("shared_document_scope_invalid") from None
    if (format not in {"markdown", "okf"} or type(recursive) is not bool
            or (format == "markdown" and document_type not in KINDS)
            or (format == "okf" and document_type is not None)):
        raise ProvisioningError("shared_document_options_invalid")
    documents, counts = [], {"excluded": 0, "entries": 0, "bytes": 0}
    skipped = {}

    def exclude(reason):
        counts["excluded"] += 1
        skipped[reason] = skipped.get(reason, 0) + 1

    def scan(fd, parent="", depth=0):
        if depth > 16:
            raise ProvisioningError("input_depth_exceeded")
        with os.scandir(fd) as entries:
            names = []
            for entry in entries:
                counts["entries"] += 1
                if counts["entries"] > MAX_ENTRIES:
                    raise ProvisioningError("input_entry_limit_exceeded")
                names.append(entry.name)
        for name in sorted(names):
            if name.startswith(".") or re.search(
                    r"secret|credential|password|token|private[-_]?key", name, re.I):
                exclude("hidden" if name.startswith(".") else "sensitive_name")
                continue
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if stat.S_ISLNK(info.st_mode):
                exclude("symlink")
                continue
            relative = parent + name
            if stat.S_ISDIR(info.st_mode):
                if recursive or format == "okf":
                    child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                    try:
                        scan(child, relative + "/", depth + 1)
                    finally:
                        os.close(child)
                else:
                    exclude("directory")
                continue
            if format == "okf" and name in {"index.md", "log.md"}:
                exclude("reserved")
                continue
            if (not name.endswith(".md") if format == "okf" else
                    Path(name).suffix.lower() not in {".md", ".markdown"}):
                exclude("asset")
                continue
            if (not stat.S_ISREG(info.st_mode) or len(relative) > 1024
                    or any(ord(c) < 32 or ord(c) == 127 for c in relative)):
                raise ProvisioningError("input_file_invalid")
            if info.st_size > MAX_FILE_BYTES:
                raise ProvisioningError("input_file_oversized")
            opened = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(opened, "rb") as source:
                before = os.fstat(source.fileno())
                if not stat.S_ISREG(before.st_mode):
                    raise ProvisioningError("input_file_invalid")
                raw = source.read(MAX_FILE_BYTES + 1)
                after = os.fstat(source.fileno())
            if len(raw) > MAX_FILE_BYTES:
                raise ProvisioningError("input_file_oversized")
            if ((info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns) !=
                    (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                    or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns)
                    or len(raw) != before.st_size):
                raise ProvisioningError("input_file_changed")
            try:
                content = raw.decode("utf-8")
            except UnicodeError:
                raise ProvisioningError("input_utf8_invalid") from None
            if (not content.strip() and format == "markdown") or "\x00" in content:
                raise ProvisioningError("input_content_invalid")
            counts["bytes"] += len(raw)
            if counts["bytes"] > MAX_TOTAL_BYTES:
                raise ProvisioningError("input_corpus_limit_exceeded")
            heading = next((line[2:].strip() for line in content.splitlines()
                            if line.startswith("# ") and line[2:].strip()), Path(name).stem)
            kind = document_type
            if format == "okf":
                from scripts.okf import concept

                metadata, reason = concept(content)
                if reason:
                    exclude(reason)
                    continue
                kind = metadata["type"]
                if not valid_document_type(kind):
                    raise ProvisioningError("okf_type_invalid")
                title = metadata.get("title")
                heading = title if isinstance(title, str) and title.strip() else Path(name).stem
                # Multiline display metadata stays verbatim in content; the
                # scalar Search title must satisfy the shared-reader contract.
                heading = "".join(" " if ord(c) < 32 or ord(c) == 127 else c for c in heading)
            if len(documents) >= MAX_DOCUMENTS:
                raise ProvisioningError("input_corpus_limit_exceeded")
            identity = json.dumps([*scope.values(), relative], ensure_ascii=False,
                                  separators=(",", ":")).encode("utf-8")
            documents.append({
                "id": "shared-md-v1-" + sha256(identity).hexdigest(), **scope,
                "source_path": relative, "source_sha256": sha256(raw).hexdigest(),
                "title": heading[:512], "document_type": kind,
                "content": content, "trust": "untrusted-grounding"})

    try:
        root = _root_fd(folder)
        try:
            scan(root)
        finally:
            os.close(root)
    except (OSError, ValueError):
        raise ProvisioningError("input_unreadable") from None
    if not documents:
        error = ProvisioningError("input_no_documents")
        if format == "okf":
            error.skipped_entries = skipped
        raise error
    documents.sort(key=lambda item: item["source_path"])
    result = {"status": "prepared", "applied": False, "index_definition": schema,
              "documents": documents, "excluded_entries": counts["excluded"]}
    if format == "okf":
        result["okf_version"] = "0.3"
        result["skipped_entries"] = skipped
        result["warnings"] = [{"reason": "okf_skipped_" + reason, "count": count}
                              for reason, count in sorted(skipped.items())]
    return result


async def upload(prepared, context, *, create_index=False):
    """Exact schema before writes, bounded batches, no retries/deletes; confirm every result."""
    schema, documents = prepared["index_definition"], prepared["documents"]
    index_status = await ensure_index(schema, context, create_index=create_index)
    confirmed = 0
    try:
        for start in range(0, len(documents), BATCH_SIZE):
            batch = documents[start:start + BATCH_SIZE]
            results = await call(
                lambda: context.documents.merge_or_upload_documents(documents=batch),
                context.deadline, mutation=True)
            try:
                by_key = {result.key: result for result in results}
                if len(by_key) != len(results) or set(by_key) != {item["id"] for item in batch}:
                    raise ValueError
                for result in results:
                    if (result.succeeded is not True or type(result.status_code) is not int
                            or result.status_code not in {200, 201}):
                        raise ValueError
            except (AttributeError, TypeError, ValueError):
                raise ProvisioningError("shared_document_upload_unconfirmed") from None
            for item in batch:
                checked = await call(lambda: context.documents.get_document(key=item["id"]),
                                     context.deadline)
                if not isinstance(checked, dict) or any(checked.get(k) != v for k, v in item.items()):
                    raise ProvisioningError("shared_document_readback_mismatch")
                confirmed += 1
    except ProvisioningError as error:
        error.confirmed_documents = confirmed
        error.possible_partial_write = True
        raise
    return {"status": "confirmed", "applied": True, "index": schema["name"],
            "index_status": index_status, "confirmed_documents": confirmed}


def ingest(prepared, *, env=None, create_index=False):
    env = os.environ if env is None else env
    endpoint = validate_endpoint(env.get("AZURE_AI_SEARCH_ENDPOINT"))
    index = prepared["index_definition"]["name"]
    if index == env.get("AUTOPILOT_STATE_INDEX"):
        raise ProvisioningError("shared_document_state_index_denied")
    require_admission()
    async def execute():
        result = None
        try:
            async with session(env, search_endpoint=endpoint, document_index=index,
                               timeout_seconds=120) as context:
                result = await upload(prepared, context, create_index=create_index)
            return result
        except ProvisioningError as error:
            if result is not None:
                error.confirmed_documents = result["confirmed_documents"]
                error.possible_partial_write = True
            raise
    return asyncio.run(execute())


def configured_scope(env, deployment, agent, instance, corpus):
    from scripts.project_config import compose

    if deployment.get("offline_example") is True:
        raise ProvisioningError("shared_document_offline_example_denied")
    if deployment.get("tenant_id") != env.get("AZURE_TENANT_ID"):
        raise ProvisioningError("project_source_tenant_mismatch")
    project = compose(env, agent, deployment["runtime_sources"])
    scope = project["agent"]["read_sources"]["instances"].get(instance)
    if scope is None or scope["shared"] is None:
        raise ProvisioningError("shared_document_instance_not_configured")
    shared = scope["shared"]
    if corpus not in shared["corpora"]:
        raise ProvisioningError("shared_document_corpus_not_configured")
    return {"index": shared["index"], "tenant": scope["tenant"], "owner": shared["owner"],
            "program": scope["program"], "corpus": corpus}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--index", help="Dedicated shared-documents-* index.")
    for field in ("tenant", "owner", "program"):
        parser.add_argument("--" + field)
    parser.add_argument("--corpus", required=True)
    parser.add_argument("--deployment-config", type=Path)
    parser.add_argument("--instance")
    parser.add_argument("--agent-config", type=Path,
                        default=Path(__file__).resolve().parents[1] / "config/agent.json")
    parser.add_argument("--format", choices=("markdown", "okf"), default="markdown",
                        help="OKF v0.3 bundle tree; YAML parser admission currently unavailable.")
    parser.add_argument("--type", dest="document_type", choices=KINDS,
                        help="Required for Markdown; forbidden for OKF (type comes from YAML).")
    parser.add_argument("--recursive", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Default: emit schema and full documents.")
    mode.add_argument("--apply", action="store_true", help="Upload to an existing exact-schema index.")
    parser.add_argument("--create-index", action="store_true",
                        help="With --apply only: create the dedicated index if missing; never update.")
    args = parser.parse_args(argv)
    try:
        if args.create_index and not args.apply:
            raise ProvisioningError("shared_document_create_requires_apply")
        scope = {field: getattr(args, field) for field in
                 ("index", "tenant", "owner", "program", "corpus")}
        if args.deployment_config is not None:
            if args.instance is None:
                raise ProvisioningError("shared_document_instance_required")
            resolved = configured_scope(
                os.environ, json.loads(args.deployment_config.read_text(encoding="utf-8")),
                json.loads(args.agent_config.read_text(encoding="utf-8")), args.instance, args.corpus)
            if any(value is not None and value != resolved[key] for key, value in scope.items()):
                raise ProvisioningError("shared_document_configured_scope_mismatch")
            scope = resolved
        elif args.instance is not None or any(value is None for value in scope.values()):
            raise ProvisioningError("shared_document_scope_required")
        prepared = prepare(args.folder, **scope,
                           document_type=args.document_type, recursive=args.recursive,
                           format=args.format)
        result = ingest(prepared, create_index=args.create_index) if args.apply else prepared
    except (OSError, ValueError, KeyError, TypeError):
        print(json.dumps({"status": "failed", "reason": "shared_document_config_unreadable"}))
        return 1
    except (ProvisioningError, AgentError) as error:
        result = {"status": "failed", "reason": str(error)}
        for field in ("confirmed_documents", "possible_partial_write", "cleanup_failed",
                      "skipped_entries"):
            if hasattr(error, field):
                result[field] = getattr(error, field)
        print(json.dumps(result))
        return 1
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
