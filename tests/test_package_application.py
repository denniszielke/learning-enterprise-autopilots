import contextlib
from hashlib import sha256
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tomllib
import unittest
from unittest.mock import patch
from uuid import uuid4

from scripts import package_application as packaging
from scripts.package_policy import PolicyError
from src.program_coordinator import activity_host
from src.program_coordinator.foundry import AgentError


ROOT = Path(__file__).resolve().parents[1]
REGISTRY = "approvedregistry.azurecr.io"
RUNTIME = REGISTRY + "/runtime/python@sha256:" + "a" * 64
IMAGE = REGISTRY + "/autopilot:source"


class PackagingTests(unittest.TestCase):
    def setUp(self):
        self.root = ROOT / ("packaging-test-" + uuid4().hex)
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)
        for name in packaging.SOURCE_FILES:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)

    def test_real_source_archive_excludes_nonapplication_inputs_and_runs_offline_gate(self):
        (self.root / "src/program_coordinator/personal.json").write_text("not shipped")
        (self.root / "src/program_coordinator/private.py").write_text("not shipped")
        result = packaging.package(self.root, output="source.tar")
        self.assertEqual(result["kind"], "source_archive")
        self.assertFalse(result["image_build_approved"])
        extracted = self.root / "extracted"
        extracted.mkdir()
        with tarfile.open(self.root / "source.tar") as archive:
            self.assertEqual(set(archive.getnames()),
                             set(packaging.SOURCE_FILES) | {"SOURCE_MANIFEST.json"})
            self.assertIn("src/__init__.py", archive.getnames())
            self.assertIn("src/program_coordinator/activity_host.py", archive.getnames())
            self.assertNotIn("Dockerfile", archive.getnames())
            manifest = json.load(archive.extractfile("SOURCE_MANIFEST.json"))
            self.assertEqual(set(manifest["files"]), set(packaging.SOURCE_FILES))
            for name, digest in manifest["files"].items():
                self.assertEqual(sha256(archive.extractfile(name).read()).hexdigest(), digest, name)
            self.assertFalse(manifest["sdk_admitted"])
            archive.extractall(extracted, filter="data")
        checked = subprocess.run(
            [sys.executable, "-m", "scripts.package_policy"], cwd=extracted,
            capture_output=True, text=True, timeout=10)
        self.assertEqual(checked.returncode, 1, checked.stderr)
        self.assertEqual(json.loads(checked.stdout)["reason"],
                         "dependencies_declared_acquisition_unverified")
        self.assertIn("ruamel.yaml>=0.18.6", json.loads(checked.stdout)["required_dependencies"])
        self.assertFalse(json.loads(checked.stdout)["install_approved"])
        host = subprocess.run(
            [sys.executable, "-m", "src.program_coordinator.activity_host",
             "--validate-config", "--config", str(ROOT / "config/agent.json"),
             "--host-config", str(ROOT / "config/activity-host.json")],
            cwd=extracted, capture_output=True, text=True, timeout=10)
        self.assertEqual(host.returncode, 0, host.stderr)
        self.assertFalse(json.loads(host.stdout)["cloud_contacted"])
        ontology = subprocess.run(
            [sys.executable, "-c",
             "from src.program_coordinator.read_sources import ontology_result; "
             "import json; print(json.dumps(ontology_result('APPROVED_BY')))"],
            cwd=extracted, capture_output=True, text=True, timeout=10)
        self.assertEqual(ontology.returncode, 0, ontology.stderr)
        self.assertEqual(json.loads(ontology.stdout)["edges"][0]["label"], "APPROVED_BY")

    def test_acr_recipe_is_usable_but_not_build_approval_and_archive_is_reproducible(self):
        options = dict(registry=REGISTRY, runtime_image=RUNTIME, output_image=IMAGE)
        result = packaging.package(self.root, output="one.tar", **options)
        packaging.package(self.root, output="two.tar", **options)
        self.assertEqual((self.root / "one.tar").read_bytes(), (self.root / "two.tar").read_bytes())
        self.assertEqual(result["kind"], "container_build_context")
        self.assertFalse(result["images"]["provenance_verified"])
        with tarfile.open(self.root / "one.tar") as archive:
            recipe = archive.extractfile("Dockerfile").read().decode()
            self.assertIn("FROM " + RUNTIME + "\n", recipe)
            self.assertNotIn("RUN ", recipe)
            self.assertNotIn("pip install", recipe)
            self.assertIn("USER 10001:10001", recipe)
            self.assertIn("HOST=0.0.0.0 PORT=8088", recipe)
            self.assertIn("http://127.0.0.1:8088/readiness", recipe)
            self.assertIn('"src.program_coordinator.activity_host"', recipe)
            self.assertNotIn("/run/autopilot/", recipe)
            self.assertIn("CMD []", recipe)
            self.assertNotIn("config/agent.json", archive.getnames())
            ignore = archive.extractfile(".dockerignore").read().decode()
            self.assertIn("**\n", ignore)
            self.assertIn("!src/program_coordinator/\n", ignore)
            self.assertEqual(ignore.count("!src/\n"), 1)
            manifest = json.load(archive.extractfile("SOURCE_MANIFEST.json"))
            self.assertEqual(manifest["activity_paths"], ["/api/messages", "/activity/messages"])
            self.assertFalse(manifest["image_build_approved"])

    def test_public_cross_registry_unpinned_and_injection_image_references_denied(self):
        for registry, runtime, image in (
            ("docker.io", "docker.io/python@sha256:" + "a" * 64, IMAGE),
            (REGISTRY, "python:3.13", IMAGE),
            (REGISTRY, REGISTRY + "/runtime:latest", IMAGE),
            (REGISTRY, "other.azurecr.io/runtime@sha256:" + "a" * 64, IMAGE),
            (REGISTRY, RUNTIME, "other.azurecr.io/autopilot:source"),
            (REGISTRY, RUNTIME + "\nRUN false", IMAGE),
            (REGISTRY, RUNTIME, IMAGE + "?credential=x"),
            (REGISTRY, RUNTIME, None),
        ):
            with self.subTest(runtime=runtime, image=image), self.assertRaises(PolicyError):
                packaging.package(self.root, registry=registry, runtime_image=runtime,
                                  output_image=image)

    def test_symlink_and_missing_required_source_fail_before_artifact_write(self):
        path = self.root / "src/program_coordinator/agent.py"
        path.unlink()
        with self.assertRaisesRegex(PolicyError, "^application_source_missing$"):
            packaging.package(self.root, output="source.tar")
        path.symlink_to(self.root / "src/program_coordinator/app.py")
        with self.assertRaisesRegex(PolicyError, "^application_symlink_denied$"):
            packaging.package(self.root, output="source.tar")
        self.assertFalse((self.root / "source.tar").exists())

    def test_real_manifest_mutation_does_not_ship_invalid_or_bypassed_policy(self):
        path = self.root / "pyproject.toml"
        content = path.read_text()
        dependency = next(value for value in tomllib.loads(content)["project"]["dependencies"]
                          if value.startswith("azure-identity>="))
        path.write_text(content.replace(dependency,
                                        "azure-identity @ https://example.invalid/a.whl", 1))
        with self.assertRaisesRegex(PolicyError, "^manifest_dependencies_denied$"):
            packaging.package(self.root, output="source.tar")
        self.assertFalse((self.root / "source.tar").exists())

    def test_outputs_are_exclusive_repository_relative_and_never_follow_links(self):
        packaging.package(self.root, output="source.tar")
        original = (self.root / "source.tar").read_bytes()
        for output in ("source.tar", "../elsewhere.tar", str(self.root / "absolute.tar")):
            with self.subTest(output=output), self.assertRaises(PolicyError):
                packaging.package(self.root, output=output)
        (self.root / "linked").symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(PolicyError, "^application_symlink_denied$"):
            packaging.package(self.root, output="linked/other.tar")
        self.assertEqual((self.root / "source.tar").read_bytes(), original)

    def test_execution_flags_fail_before_source_access_or_output_creation(self):
        for flag in ("--build", "--push", "--deploy"):
            stream = io.StringIO()
            with patch.object(packaging, "source_payload") as source, contextlib.redirect_stdout(stream):
                self.assertEqual(packaging.main([flag, "--output", "never.tar"]), 1)
            source.assert_not_called()
            self.assertEqual(json.loads(stream.getvalue())["reason"],
                             "application_image_execution_not_admitted")


class ListenerTests(unittest.TestCase):
    def test_loopback_default_explicit_container_and_operator_port(self):
        self.assertEqual(activity_host.listener({}), ("127.0.0.1", 8088))
        self.assertEqual(activity_host.listener({"HOST": "0.0.0.0", "PORT": "8088"}),
                         ("0.0.0.0", 8088))
        self.assertEqual(activity_host.listener({"PORT": "8188"}), ("127.0.0.1", 8188))

    def test_bad_listener_is_rejected_before_application_sdk_auth_construction(self):
        for env in ({"HOST": "example.invalid"}, {"PORT": "0"}, {"PORT": "65536"},
                    {"PORT": "+8088"}, {"PORT": " 8088"}, {"PORT": "bad"}):
            with self.subTest(env=env):
                with self.assertRaisesRegex(AgentError, "^activity_listener_invalid$"):
                    activity_host.listener(env)
                stream = io.StringIO()
                with patch.dict("os.environ", env, clear=True), \
                        patch.object(activity_host, "create_application") as create, \
                        contextlib.redirect_stdout(stream):
                    self.assertEqual(activity_host.main(["--validate-config"]), 1)
                create.assert_not_called()
                self.assertEqual(json.loads(stream.getvalue())["reason"], "activity_listener_invalid")


if __name__ == "__main__":
    unittest.main()
