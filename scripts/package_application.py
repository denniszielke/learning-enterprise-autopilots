"""Offline application source packaging, never dependency/image/cloud execution."""

from __future__ import annotations

import argparse
import ast
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import tarfile

from scripts.package_policy import PolicyError, SafeParser, validate_configs, validate_manifest


ROOT = Path(__file__).resolve().parents[1]
MODULES = (
    "__init__.py", "__main__.py", "activity_host.py", "agent.py", "app.py",
    "collaboration.py", "foundry.py", "memory.py", "response_format.py",
    "sdk_runtime.py", "telemetry.py", "read_sources.py", "shared_documents.py",
)
SOURCE_FILES = (
    "src/__init__.py",
    *(f"src/program_coordinator/{name}" for name in MODULES),
    "src/graph_ui/__init__.py", "src/graph_ui/contracts.py", "src/graph_ui/sdk.py",
    "config/ontology.json",
    "scripts/package_policy.py", "pyproject.toml", "requirements.txt", "constraints.txt",
    "pip.conf", ".npmrc", "THIRD_PARTY_NOTICES",
)
REGISTRY = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\.azurecr\.io")
REPOSITORY = r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*(?:/[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*)*"


def require(condition, reason):
    if not condition:
        raise PolicyError(reason)


def no_links(path):
    require(not any(item.is_symlink() for item in (path, *path.parents)),
            "application_symlink_denied")


def image_contract(registry, runtime_image, output_image):
    """Validate references only: registry selection/digests are not provenance."""
    if all(value is None for value in (registry, runtime_image, output_image)):
        return None
    require(all(type(value) is str for value in (registry, runtime_image, output_image)),
            "application_image_contract_incomplete")
    require(REGISTRY.fullmatch(registry) is not None, "application_registry_invalid")
    prefix = re.escape(registry) + "/"
    require(re.fullmatch(prefix + REPOSITORY + r"@sha256:[0-9a-f]{64}", runtime_image)
            is not None, "application_runtime_image_invalid")
    require(re.fullmatch(prefix + REPOSITORY + r":[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}",
                         output_image) is not None, "application_output_image_invalid")
    return {"registry": registry, "runtime_image": runtime_image, "output_image": output_image,
            "reference_validation_only": True, "provenance_verified": False}


def dockerfile(runtime_image):
    # No RUN/pip step: the independently admitted runtime must already contain
    # Python and the entire compatible dependency graph, with verified provenance.
    return f"""FROM {runtime_image}
WORKDIR /app
ENV HOST=0.0.0.0 PORT=8088 PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --chown=10001:10001 src/ ./src/
COPY --chown=10001:10001 config/ontology.json ./config/ontology.json
COPY --chown=10001:10001 scripts/package_policy.py ./scripts/package_policy.py
COPY --chown=10001:10001 pyproject.toml requirements.txt constraints.txt pip.conf .npmrc THIRD_PARTY_NOTICES SOURCE_MANIFEST.json ./
USER 10001:10001
EXPOSE 8088
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8088/readiness', timeout=3).close()"]
ENTRYPOINT ["python", "-m", "src.program_coordinator.activity_host"]
CMD []
"""


def source_payload(root):
    no_links(root)
    for name in SOURCE_FILES:
        no_links(root / name)
        require((root / name).is_file(), "application_source_missing")
    declarations = validate_manifest(root)
    validate_configs(root)
    require(bool(declarations), "application_sdk_declarations_missing")
    files = {}
    for name in SOURCE_FILES:
        content = (root / name).read_bytes()
        if name.endswith(".py"):
            try:
                ast.parse(content, filename=name)
            except (SyntaxError, ValueError):
                raise PolicyError("application_source_invalid") from None
        files[name] = content
    return files, declarations


def package(root=ROOT, *, output=None, registry=None, runtime_image=None, output_image=None,
            execute=False):
    require(not execute, "application_image_execution_not_admitted")
    images = image_contract(registry, runtime_image, output_image)
    files, declarations = source_payload(root)
    manifest = {
        "schema_version": 1, "kind": "application_source",
        "files": {name: sha256(content).hexdigest() for name, content in files.items()},
        "required_dependencies": list(declarations), "images": images,
        "listener": {"local": "127.0.0.1", "container": "0.0.0.0", "port": 8088},
        "activity_paths": ["/api/messages", "/activity/messages"],
        "health_paths": ["/", "/liveness", "/readiness", "/api/health"],
        "runtime_configs": ["AUTOPILOT_AGENT_CONFIG_JSON", "AUTOPILOT_HOST_CONFIG_JSON"],
        "sdk_admitted": False, "image_build_approved": False,
        "host_registration_verified": False,
    }
    files["SOURCE_MANIFEST.json"] = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    if images:
        files["Dockerfile"] = dockerfile(runtime_image).encode()
        # Only generated/allowlisted members can enter a context. Runtime config
        # and secrets must be supplied externally, never copied into image layers.
        files[".dockerignore"] = (
            "**\n!src/\n!src/program_coordinator/\n"
            "!src/graph_ui/\n!config/\n!scripts/\n"
            + "".join(f"!{name}\n" for name in files) + "!Dockerfile\n"
        ).encode()
    if output is not None:
        output = Path(output)
        require(not output.is_absolute() and ".." not in output.parts,
                "application_output_path_invalid")
        target = root / output
        no_links(target)
        require(not target.exists(), "application_output_exists")
        require(target.parent.is_dir(), "application_output_parent_missing")
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as archive:
            for name, content in sorted(files.items()):
                member = tarfile.TarInfo(name)
                member.size, member.mode, member.mtime = len(content), 0o644, 0
                archive.addfile(member, io.BytesIO(content))
        with target.open("xb") as destination:
            destination.write(stream.getvalue())
    return {
        "status": "source_packaged" if output is not None else "source_validated",
        "kind": "container_build_context" if images else "source_archive",
        "files": sorted(files), "images": images,
        "sdk_admitted": False, "image_build_approved": False, "image_built": False,
        "image_pushed": False, "resources_deployed": False, "host_registered": False,
        "cloud_contacted": False,
        "blockers": ["sdk_acquisition_unverified", "runtime_image_provenance_unverified",
                     "tenant_registration_and_consent_unverified"],
    }


def main(argv=None):
    parser = SafeParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New repository-relative tar; parent must exist.")
    parser.add_argument("--registry", help="Operator-selected approved ACR login server.")
    parser.add_argument("--runtime-image", help="Same-registry runtime reference pinned by SHA256.")
    parser.add_argument("--output-image", help="Same-registry application repository:tag intent.")
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--push", action="store_true")
    parser.add_argument("--deploy", action="store_true")
    try:
        args = parser.parse_args(argv)
        result = package(output=args.output, registry=args.registry,
                         runtime_image=args.runtime_image, output_image=args.output_image,
                         execute=args.build or args.push or args.deploy)
    except PolicyError as error:
        result = {"status": "blocked", "reason": str(error), "cloud_contacted": False}
    except (OSError, ValueError, TypeError):
        result = {"status": "blocked", "reason": "application_input_unreadable",
                  "cloud_contacted": False}
    print(json.dumps(result, sort_keys=True))
    return 1 if result["status"] == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main())
