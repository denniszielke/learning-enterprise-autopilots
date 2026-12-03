import json
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from scripts import package_policy as policy


def metadata(timestamp="2026-11-19T23:59:59Z", url=None, **extra):
    return {
        "files": [{
            "filename": "example-1.0-py3-none-any.whl",
            "upload-time": timestamp,
            "url": url or policy.ARTIFACT_PREFIXES["python"]
            + "example/1.0/example-1.0-py3-none-any.whl",
            **extra,
        }]
    }


class PublicationTests(unittest.TestCase):
    def test_last_pre_cutoff_day_is_allowed(self):
        for timestamp in (
            "2026-11-19T00:00:00Z",
            "2026-11-19T23:59:59.999999Z",
            "2026-11-20T01:59:59+02:00",
        ):
            with self.subTest(timestamp=timestamp):
                policy.validate_publication(timestamp)

    def test_cutoff_and_later_are_denied(self):
        for timestamp in (
            "2026-11-20T00:00:00Z",
            "2026-11-20T00:00:00.000001Z",
            "2026-11-19T19:00:00-05:00",
        ):
            with self.subTest(timestamp=timestamp), self.assertRaisesRegex(
                policy.PolicyError, "^publication_after_cutoff$"
            ):
                policy.validate_publication(timestamp)

    def test_unparseable_timestamps_are_denied(self):
        for timestamp in (
            None,
            "",
            "2026-11-19",
            "2026-11-19T23:59:59",
            "2026-11-19T23:59:59-00:00",
            "2026-11-19T23:59:59+24:00",
            "2026-02-30T00:00:00Z",
        ):
            with self.subTest(timestamp=timestamp), self.assertRaisesRegex(
                policy.PolicyError, "^publication_missing_or_ambiguous$"
            ):
                policy.validate_publication(timestamp)


class FeedTests(unittest.TestCase):
    def test_exact_configured_feed_and_artifact_boundaries(self):
        policy.validate_url(policy.FEEDS["python"], "python")
        policy.validate_url(policy.FEEDS["npm"] + "package", "npm")
        artifact = policy.ARTIFACT_PREFIXES["python"]
        policy.validate_url(artifact + "example/1.0/example.whl",
                            "python", allow_artifacts=True)
        for url in (
            "https://pypi.org/simple/example",
            "https://packagefeedproxy.microsoft.io/npm/example",
            policy.FEEDS["python"] + "?token=not-approved",
        ):
            with self.subTest(url=url), self.assertRaisesRegex(
                policy.PolicyError, "^provenance_feed_unapproved$"
            ):
                policy.validate_url(url, "python")

    def test_artifact_host_is_limited_to_exact_prefix(self):
        prefix = policy.ARTIFACT_PREFIXES["python"]
        for url in (
            prefix.replace(
                "49d7402f-07bb-4b18-a9ce-086e6e98a554",
                "00000000-0000-0000-0000-000000000000",
            ) + "example.whl",
            "https://ms-feed-25.pkgs.visualstudio.com/unrelated/example.whl",
        ):
            with self.subTest(url=url), self.assertRaisesRegex(
                policy.PolicyError, "^provenance_feed_unapproved$"
            ):
                policy.validate_url(url, "python", allow_artifacts=True)

    def test_python_inspection_uses_only_exact_simple_metadata_endpoint(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.geturl.return_value = policy.FEEDS["python"] + "/example-name/"
        response.status = 200
        response.read.return_value = b'{"files":[]}'
        with patch.object(policy.urllib.request, "build_opener") as build:
            build.return_value.open.return_value = response
            self.assertEqual(policy.inspect_python_feed("Example_Name"), {"files": []})
            request = build.return_value.open.call_args.args[0]
            self.assertEqual(
                request.full_url, policy.FEEDS["python"] + "/example-name/"
            )
            self.assertEqual(
                request.get_header("Accept"),
                "application/vnd.pypi.simple.v1+json",
            )
            self.assertEqual(build.return_value.open.call_args.kwargs, {"timeout": 20})

    def test_selected_version_uses_earliest_matching_creation_time(self):
        value = metadata()
        value["files"].append({
            **value["files"][0],
            "filename": "example-1.0.tar.gz",
            "upload-time": "2026-11-18T00:00:00Z",
        })
        selected = policy.validate_selected_version("example==1.0", value)
        self.assertEqual(selected["published"], "2026-11-18T00:00:00Z")

    def test_yanked_hash_and_extra_metadata_do_not_change_admission(self):
        value = metadata(yanked=True, hashes={"sha256": "ignored"})
        policy.validate_selected_version("example==1.0", value)

    def test_selected_version_requires_matching_pre_cutoff_metadata(self):
        cases = (
            (metadata(timestamp="2026-11-20T00:00:00Z"), "publication_after_cutoff"),
            (metadata(timestamp=None), "publication_missing_or_ambiguous"),
            (metadata(url="https://pypi.org/packages/example.whl"),
             "provenance_feed_unapproved"),
            ({"files": []}, "publication_version_missing"),
        )
        for value, reason in cases:
            with self.subTest(reason=reason), self.assertRaisesRegex(
                policy.PolicyError, "^" + reason + "$"
            ):
                policy.validate_selected_version("example==1.0", value)


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(policy.ROOT) / "tests" / (".package-policy-" + uuid4().hex)
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)
        for name in ("pyproject.toml", "requirements.txt", "pip.conf", ".npmrc"):
            shutil.copyfile(policy.ROOT / name, self.root / name)

    @staticmethod
    def loader(package):
        return metadata()

    def result(self, **kwargs):
        return policy.check_repository(self.root, metadata_loader=kwargs.get(
            "metadata_loader", self.loader
        ))

    def test_repository_approves_aligned_exact_pins_and_feeds(self):
        versions = policy.validate_manifest(self.root)
        result = policy.check_repository(self.root, metadata_loader=lambda package: {
            "files": [{
                "filename": next(
                    f"{package.replace('-', '_')}-{pin.split('==', 1)[1]}"
                    "-py3-none-any.whl"
                    for pin in versions
                    if pin.split("==", 1)[0] == package
                ),
                "upload-time": "2026-11-19T12:00:00Z",
                "url": policy.ARTIFACT_PREFIXES["python"]
                + f"{package}/1.0/example.whl",
            }]
        })
        self.assertTrue(result["approved"])
        self.assertTrue(result["install_approved"])
        self.assertEqual(result["reason"], "dependencies_feed_approved")
        self.assertEqual(result["required_dependencies"], list(versions))
        self.assertEqual(len(result["publications"]), len(versions))

    def test_non_exact_pins_and_manifest_mismatches_are_denied(self):
        pyproject = self.root / "pyproject.toml"
        original = pyproject.read_text(encoding="utf-8")
        pyproject.write_text(
            original.replace(
                f'"{policy.validate_manifest(self.root)[0]}"',
                '"ruamel.yaml>=0.18.6"',
            ),
            encoding="utf-8",
        )
        self.assertEqual(self.result()["reason"], "dependency_pin_invalid")
        pyproject.write_text(original, encoding="utf-8")
        requirements = self.root / "requirements.txt"
        requirements.write_text("example==1.0\n", encoding="utf-8")
        self.assertEqual(self.result()["reason"], "dependency_manifests_mismatch")

    def test_approved_feed_configuration_is_exact(self):
        pip = self.root / "pip.conf"
        original = pip.read_text(encoding="utf-8")
        pip.write_text(original.replace(policy.FEEDS["python"], "https://pypi.org/simple"))
        self.assertEqual(self.result()["reason"], "pip_config_unapproved")
        pip.write_text(original)
        npm = self.root / ".npmrc"
        npm.write_text("registry=https://registry.npmjs.org/\n")
        self.assertEqual(self.result()["reason"], "npm_config_unapproved")

    def test_other_manifest_and_constraint_discovery_is_not_policy_input(self):
        for name in ("package-lock.json", "uv.lock", "requirements-dev.txt", "setup.py"):
            (self.root / name).write_text("unrelated", encoding="utf-8")
        (self.root / "constraints.txt").write_text("-e ../ignored\n", encoding="utf-8")
        self.assertTrue(self.result(metadata_loader=lambda package: self.metadata_for(package))[
            "approved"
        ])

    def metadata_for(self, package):
        pin = next(item for item in policy.validate_manifest(self.root)
                   if item.split("==", 1)[0] == package)
        version = pin.split("==", 1)[1]
        return {
            "files": [{
                "filename": f"{package.replace('-', '_')}-{version}-py3-none-any.whl",
                "upload-time": "2026-11-19T12:00:00Z",
                "url": policy.ARTIFACT_PREFIXES["python"]
                + f"{package}/{version}/example.whl",
            }]
        }

    def test_feed_or_version_failures_are_structured_and_do_not_echo_input(self):
        versions = policy.validate_manifest(self.root)

        def future(package):
            pin = next(item for item in versions if item.split("==", 1)[0] == package)
            version = pin.split("==", 1)[1]
            value = metadata(timestamp="2026-11-20T00:00:00Z")
            value["files"][0]["filename"] = (
                f"{package.replace('-', '_')}-{version}-py3-none-any.whl"
            )
            return value

        result = policy.check_repository(self.root, metadata_loader=future)
        self.assertEqual(result, {
            "approved": False,
            "reason": "publication_after_cutoff",
            "install_approved": False,
        })
        self.assertNotIn("2026-11-20", json.dumps(result))

    def test_cli_invalid_arguments_use_fixed_output(self):
        failure = subprocess.run(
            ["python", "-m", "scripts.package_policy", "--DO_NOT_ECHO_SECRET"],
            cwd=policy.ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(failure.returncode, 1)
        self.assertEqual(json.loads(failure.stdout)["reason"], "cli_arguments_invalid")
        self.assertNotIn("DO_NOT_ECHO_SECRET", failure.stdout + failure.stderr)
        self.assertEqual(failure.stderr, "")


if __name__ == "__main__":
    unittest.main()
