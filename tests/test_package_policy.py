import copy
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from scripts import package_policy as policy


def provenance(ecosystem="python"):
    return {"url": policy.FEEDS[ecosystem].rstrip("/") + "/example", "redirects": []}


def node(name="example", ecosystem="python"):
    return {
        "id": f"{ecosystem}:{name}==1.0",
        "ecosystem": ecosystem,
        "name": name,
        "version": "1.0",
        "dependencies": [],
        "publication": {
            "timestamp": "2026-11-18T23:59:59.999999Z",
            "yanked": False,
            "metadata": provenance(ecosystem),
        },
        "artifacts": [{
            "timestamp": "2026-11-18T23:59:59.999999Z",
            "yanked": False,
            "provenance": provenance(ecosystem),
        }],
    }


def graph():
    direct = node()
    transitive = node("transitive", "npm")
    direct["dependencies"] = [transitive["id"]]
    return {"schema_version": 1, "roots": [direct["id"]], "nodes": [direct, transitive]}


class PublicationTests(unittest.TestCase):
    def assert_denied(self, timestamp, yanked=False, reason="publication_missing_or_ambiguous"):
        with self.assertRaisesRegex(policy.PolicyError, "^" + reason + "$"):
            policy.validate_publication(timestamp, yanked)

    def test_exact_boundary_and_entire_last_day(self):
        for timestamp in ("2026-11-18T00:00:00Z", "2026-11-18T23:59:59.999999Z"):
            with self.subTest(timestamp=timestamp):
                policy.validate_publication(timestamp, False)
        for timestamp in ("2026-11-19T00:00:00Z", "2026-11-19T00:00:00.000001Z"):
            with self.subTest(timestamp=timestamp):
                self.assert_denied(timestamp, reason="publication_after_cutoff")

    def test_timezone_normalization_on_both_sides(self):
        policy.validate_publication("2026-11-19T01:59:59+02:00", False)
        policy.validate_publication("2026-11-18T18:59:59-05:00", False)
        for timestamp in ("2026-11-19T02:00:00+02:00", "2026-11-18T19:00:00-05:00"):
            self.assert_denied(timestamp, reason="publication_after_cutoff")

    def test_missing_invalid_and_ambiguous_timestamps(self):
        for timestamp in (
            None, 123, True, "", "2026-11-18", "2026-11-18T23:59:59",
            "2026-11-18 23:59:59Z", "2026-11-18T23:59:59-00:00",
            "2026-11-18T23:59:59+00:60", "2026-11-18T23:59:59+24:00",
            "2026-11-18T23:59:60Z", "2026-02-30T00:00:00Z",
            "2026-11-18T23:59:59.9999999Z",
        ):
            with self.subTest(timestamp=timestamp):
                self.assert_denied(timestamp)

    def test_yanked_requires_literal_false(self):
        for yanked in (True, None, 0, 1, "", "false", [], {}):
            with self.subTest(yanked=yanked):
                self.assert_denied("2026-11-18T00:00:00Z", yanked, "yanked_or_unverifiable")


class EvidenceTests(unittest.TestCase):
    def assert_denied(self, evidence, reason):
        with self.assertRaisesRegex(policy.PolicyError, "^" + reason + "$"):
            policy.validate_evidence(evidence)

    def test_consistent_direct_and_transitive_fragments_not_acquisition_proof(self):
        self.assertEqual(policy.validate_evidence(graph()), 2)

    def test_empty_graph(self):
        self.assertEqual(policy.validate_evidence({"schema_version": 1, "roots": [], "nodes": []}), 0)

    def test_every_node_and_artifact_publication_is_checked(self):
        for index in (0, 1):
            for location in ("publication", "artifact"):
                for field, value, reason in (
                    ("timestamp", None, "publication_missing_or_ambiguous"),
                    ("timestamp", "2026-11-19T00:00:00Z", "publication_after_cutoff"),
                    ("yanked", True, "yanked_or_unverifiable"),
                    ("yanked", 0, "yanked_or_unverifiable"),
                ):
                    with self.subTest(index=index, location=location, field=field, value=value):
                        evidence = graph()
                        record = (evidence["nodes"][index]["publication"] if location == "publication"
                                  else evidence["nodes"][index]["artifacts"][0])
                        record[field] = value
                        self.assert_denied(evidence, reason)

    def test_metadata_artifact_and_each_redirect_for_all_nodes(self):
        for index in (0, 1):
            for location in ("metadata", "artifact"):
                for redirect in (False, True):
                    with self.subTest(index=index, location=location, redirect=redirect):
                        evidence = graph()
                        selected = evidence["nodes"][index]
                        record = (selected["publication"]["metadata"] if location == "metadata"
                                  else selected["artifacts"][0]["provenance"])
                        if redirect:
                            record["redirects"] = [record["url"], "https://files.pythonhosted.org/x"]
                        else:
                            record["url"] = "https://files.pythonhosted.org/x"
                        self.assert_denied(evidence, "provenance_feed_unapproved")

    def test_missing_transitive_and_root_nodes(self):
        evidence = graph()
        evidence["nodes"].pop()
        self.assert_denied(evidence, "graph_missing_node")
        evidence = graph()
        evidence["roots"] = ["python:absent==1.0"]
        self.assert_denied(evidence, "graph_missing_node")

    def test_unreachable_duplicates_and_no_roots(self):
        evidence = graph()
        evidence["nodes"].append(node("orphan"))
        self.assert_denied(evidence, "graph_unreachable_node")
        evidence = graph()
        evidence["nodes"].append(copy.deepcopy(evidence["nodes"][0]))
        self.assert_denied(evidence, "graph_duplicate")
        evidence = graph()
        evidence["roots"] = []
        self.assert_denied(evidence, "graph_unreachable_node")

    def test_missing_artifact_evidence(self):
        evidence = graph()
        evidence["nodes"][1]["artifacts"] = []
        self.assert_denied(evidence, "artifact_evidence_missing")

    def test_additional_artifacts_are_not_skipped(self):
        evidence = graph()
        artifact = copy.deepcopy(evidence["nodes"][1]["artifacts"][0])
        artifact["timestamp"] = "2026-11-19T00:00:00Z"
        evidence["nodes"][1]["artifacts"].append(artifact)
        self.assert_denied(evidence, "publication_after_cutoff")

    def test_self_asserted_trust_and_unknown_schema_denied(self):
        evidence = graph()
        evidence["trusted"] = True
        self.assert_denied(evidence, "evidence_schema_invalid")
        evidence = graph()
        evidence["nodes"][0]["trusted"] = True
        self.assert_denied(evidence, "node_schema_invalid")
        for version in (True, "1", 2):
            evidence = graph()
            evidence["schema_version"] = version
            self.assert_denied(evidence, "evidence_schema_invalid")

    def test_dependency_spec_bypasses(self):
        for value in ("name @ https://example.invalid/a.whl", "git+https://example.invalid/r",
                      "../vendored", "file:local", "/absolute/path", "https://example.invalid/x"):
            evidence = graph()
            evidence["nodes"][0]["name"] = value
            self.assert_denied(evidence, "selection_spec_unsupported")


class ProvenanceTests(unittest.TestCase):
    def test_exact_feed_path_and_approved_redirects(self):
        for ecosystem in policy.FEEDS:
            policy.validate_provenance({
                "url": policy.FEEDS[ecosystem],
                "redirects": [policy.FEEDS[ecosystem].rstrip("/") + "/first",
                              policy.FEEDS[ecosystem].rstrip("/") + "/last"],
            }, ecosystem)

    def test_url_bypass_matrix(self):
        bad_urls = (
            "http://packagefeedproxy.microsoft.io/pypi/simple/x",
            "https://packagefeedproxy.microsoft.io.evil.invalid/pypi/simple/x",
            "https://packagefeedproxy.microsoft.io:443/pypi/simple/x",
            "https://user:secret@packagefeedproxy.microsoft.io/pypi/simple/x",
            "https://packagefeedproxy.microsoft.io/pypi/simple-evil/x",
            "https://packagefeedproxy.microsoft.io/pypi/simple/../public/x",
            "https://packagefeedproxy.microsoft.io/pypi/simple/%2e%2e/x",
            "https://packagefeedproxy.microsoft.io/pypi/simple/%252e%252e/x",
            "https://packagefeedproxy.microsoft.io/pypi/simple/x?token=secret",
            "https://packagefeedproxy.microsoft.io/pypi/simple/x#fragment",
            "https://packagefeedproxy.microsoft.io/pypi/simple\\x",
            "https://packagefeedproxy.microsoft.io/pypi/simple//x",
            "https://packagefeedproxy.microsoft.io/npm/x",
            "https://pypi.org/simple/x", "https://api.nuget.org/x",
            "https://nuget.org/api/v2/x",
            " https://packagefeedproxy.microsoft.io/pypi/simple/x",
            "https://packagefeedproxy.microsoft.io/pypi/simple/\nx",
        )
        for url in bad_urls:
            with self.subTest(url=url), self.assertRaises(policy.PolicyError):
                policy.validate_url(url, "python")

    def test_redirect_schema_missing_or_unverifiable(self):
        for record in ({"url": policy.FEEDS["python"]},
                       {"url": policy.FEEDS["python"], "redirects": None},
                       {"url": policy.FEEDS["python"], "redirects": [], "trusted": True}):
            with self.assertRaisesRegex(policy.PolicyError, "^provenance_schema_invalid$"):
                policy.validate_provenance(record, "python")


class FeedInspectionTests(unittest.TestCase):
    def response(self, media_type, body=b"{}"):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.geturl.return_value = policy.FEEDS["python"] + "/example-name/"
        response.status = 200
        response.headers = {
            "Content-Type": media_type + "; api-version=7.2-preview.1",
            "Date": "Wed, 25 Nov 2026 15:51:09 GMT",
        }
        response.read.return_value = body
        return response

    def test_exact_endpoint_and_supported_negotiations_never_approve_install(self):
        for media_type in policy.SIMPLE_MEDIA_TYPES:
            with self.subTest(media_type=media_type):
                response = self.response(media_type)
                with patch.object(policy.urllib.request, "build_opener") as build:
                    build.return_value.open.return_value = response
                    result = policy.inspect_python_feed("Example_Name", media_type)
                    request = build.return_value.open.call_args.args[0]
                    self.assertEqual(request.full_url,
                                     policy.FEEDS["python"] + "/example-name/")
                    self.assertEqual(request.get_header("Accept"), media_type)
                    self.assertEqual(build.return_value.open.call_args.kwargs, {"timeout": 20})
                    self.assertIsInstance(build.call_args.args[0], policy.NoFeedRedirect)
                    self.assertEqual(result["body"], b"{}")
                    self.assertEqual(result["status"], 200)
                    self.assertEqual(result["http_date"], response.headers["Date"])
                    self.assertNotIn("timestamp", result)
                    self.assertFalse(result["install_approved"])

    def test_redirects_are_not_followed_or_reported_as_publication(self):
        handler = policy.NoFeedRedirect()
        for target in (policy.FEEDS["python"] + "/other/",
                       "https://files.pythonhosted.org/secret"):
            self.assertIsNone(handler.redirect_request(None, None, 302, "", {}, target))
        error = policy.urllib.error.HTTPError(
            policy.FEEDS["python"] + "/example-name/", 302, "", {}, None)
        with patch.object(policy.urllib.request, "build_opener") as build:
            build.return_value.open.side_effect = error
            with self.assertRaisesRegex(policy.PolicyError, "^inspection_redirect_denied$"):
                policy.inspect_python_feed("example-name", "text/html")
            self.assertEqual(build.return_value.open.call_count, 1)

    def test_off_feed_artifacts_and_sidecars_remain_unfetched_unapproved_metadata(self):
        artifact_url = "https://ms-feed-25.pkgs.visualstudio.com/example.whl"
        bodies = {
            "application/vnd.pypi.simple.v1+json": json.dumps({
                "meta": {"api-version": "1.1"},
                "files": [{
                    "filename": "example-12.2.0b1-py3-none-any.whl",
                    "url": artifact_url,
                    "upload-time": "2026-11-16T20:01:27Z",
                    "yanked": False,
                    "core-metadata": {"sha256": "0" * 64},
                }],
            }).encode(),
            "text/html": (
                f'<a href="{artifact_url}" data-core-metadata="sha256={"0" * 64}">'
                "example-12.2.0b1-py3-none-any.whl</a>"
            ).encode(),
        }
        for media_type, body in bodies.items():
            with self.subTest(media_type=media_type), \
                    patch.object(policy.urllib.request, "build_opener") as build:
                build.return_value.open.return_value = self.response(media_type, body)
                result = policy.inspect_python_feed("example-name", media_type)
                self.assertEqual(result["body"], body)
                self.assertFalse(result["install_approved"])
                self.assertNotIn("publication", result)
                self.assertEqual(build.return_value.open.call_count, 1)
                self.assertEqual(build.return_value.open.call_args.args[0].full_url,
                                 policy.FEEDS["python"] + "/example-name/")
                with self.assertRaisesRegex(policy.PolicyError,
                                            "^provenance_feed_unapproved$"):
                    policy.validate_url(artifact_url, "python")

    def test_unapproved_names_and_media_types_never_open_network(self):
        with patch.object(policy.urllib.request, "build_opener") as build:
            for package in ("../example", "https://pypi.org/simple", "x?token=secret", ""):
                with self.assertRaisesRegex(policy.PolicyError, "^inspection_package_invalid$"):
                    policy.inspect_python_feed(package, "text/html")
            with self.assertRaisesRegex(policy.PolicyError,
                                        "^inspection_media_type_unsupported$"):
                policy.inspect_python_feed("example", "application/json")
            build.assert_not_called()

    def test_mismatched_final_url_content_type_status_and_size_fail_closed(self):
        for field, value, reason in (
            ("url", "https://files.pythonhosted.org/x", "inspection_redirect_denied"),
            ("type", "text/html", "inspection_media_type_mismatch"),
            ("status", 204, "inspection_status_unavailable"),
            ("body", b"x" * 17, "inspection_metadata_too_large"),
        ):
            with self.subTest(field=field):
                response = self.response("application/vnd.pypi.simple.v1+json")
                if field == "url":
                    response.geturl.return_value = value
                elif field == "type":
                    response.headers["Content-Type"] = value
                elif field == "status":
                    response.status = value
                else:
                    response.read.return_value = value
                with patch.object(policy, "MAX_METADATA_BYTES", 16), \
                        patch.object(policy.urllib.request, "build_opener") as build:
                    build.return_value.open.return_value = response
                    with self.assertRaisesRegex(policy.PolicyError, "^" + reason + "$"):
                        policy.inspect_python_feed("example-name",
                                                   "application/vnd.pypi.simple.v1+json")
                    if field != "body":
                        response.read.assert_not_called()

    def test_http_and_transport_failures_have_fixed_reasons(self):
        for error, reason in (
            (policy.urllib.error.HTTPError("untrusted", 404, "secret", {}, None),
             "inspection_http_unavailable"),
            (policy.urllib.error.URLError("secret"), "inspection_feed_unavailable"),
            (TimeoutError("secret"), "inspection_feed_unavailable"),
        ):
            with patch.object(policy.urllib.request, "build_opener") as build:
                build.return_value.open.side_effect = error
                with self.assertRaisesRegex(policy.PolicyError, "^" + reason + "$"):
                    policy.inspect_python_feed("example-name", "text/html")


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.root = policy.ROOT / "tests" / (".package-policy-" + uuid4().hex)
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)
        for name in ("pyproject.toml", "constraints.txt", "pip.conf", ".npmrc"):
            shutil.copyfile(policy.ROOT / name, self.root / name)

    def assert_repository_denied(self, reason, evidence=None):
        result = policy.check_repository(self.root, evidence)
        self.assertEqual(result, {"approved": False, "mode": "offline", "reason": reason,
                                  "install_approved": False})

    def write_evidence(self, value):
        path = self.root / "evidence.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def test_actual_declarations_are_not_admission_even_with_empty_evidence(self):
        for root in (policy.ROOT, self.root):
            result = policy.check_repository(root)
            self.assertFalse(result["approved"])
            self.assertFalse(result["install_approved"])
            self.assertTrue(result["declarations_valid"])
            self.assertIn("azure-ai-projects>=2.11.0", result["required_dependencies"])
            self.assertEqual(result["reason"], "dependencies_declared_acquisition_unverified")
        result = policy.check_repository(
            self.root, self.write_evidence({"schema_version": 1, "roots": [], "nodes": []}))
        self.assertFalse(result["approved"])
        self.assertFalse(result["install_approved"])

    def test_actual_manifest_dependency_mutations(self):
        path = self.root / "pyproject.toml"
        original = path.read_text(encoding="utf-8")
        for spec in ("example @ https://example.invalid/a.whl",
                     "git+https://example.invalid/r", "../vendored"):
            path.write_text(original.split("dependencies = ", 1)[0] + f"dependencies = [{json.dumps(spec)}]\n",
                            encoding="utf-8")
            self.assert_repository_denied("manifest_dependencies_denied")

    def test_valid_declaration_never_becomes_a_selected_graph_or_install_permit(self):
        path = self.root / "pyproject.toml"
        original = path.read_text()
        path.write_text(original.split("dependencies = ", 1)[0] + 'dependencies = ["example==1.0"]\n')
        result = policy.check_repository(self.root)
        self.assertFalse(result["approved"])
        self.assertTrue(result["declarations_valid"])
        self.assertFalse(result["install_approved"])
        self.assertEqual(result["required_dependencies"], ["example==1.0"])

    def test_unknown_build_optional_tool_and_dynamic_selections(self):
        path = self.root / "pyproject.toml"
        original = path.read_text(encoding="utf-8")
        for extra in (
            '\n[build-system]\nrequires = ["setuptools"]\n',
            '\n[project.optional-dependencies]\ntest = ["pytest"]\n',
            '\n[tool.poetry.dependencies]\nexample = "1.0"\n',
            '\ndynamic = ["dependencies"]\n',
        ):
            path.write_text(original + extra, encoding="utf-8")
            self.assert_repository_denied("manifest_selection_unsupported")

    def test_constraints_spec_and_override_mutations(self):
        path = self.root / "constraints.txt"
        for value in ("example==1.0", "--extra-index-url https://pypi.org/simple",
                      "-r requirements.txt", "-e ../vendored", "https://example.invalid/x.whl"):
            path.write_text(value + "\n", encoding="utf-8")
            self.assert_repository_denied("constraints_selections_denied")

    def test_pip_actual_config_mutations(self):
        path = self.root / "pip.conf"
        original = path.read_text(encoding="utf-8")
        for value in (
            original.replace(policy.FEEDS["python"], "https://pypi.org/simple"),
            original.replace("extra-index-url =", "extra-index-url = https://pypi.org/simple"),
            original.replace("find-links =", "find-links = ../vendored"),
            original + "\ntrusted-host = pypi.org\n",
            original + "\n[install]\nindex-url = https://pypi.org/simple\n",
            original + "\n[DEFAULT]\nno-index = true\n",
        ):
            path.write_text(value, encoding="utf-8")
            self.assert_repository_denied("pip_config_unapproved")

    def test_npm_actual_config_mutations(self):
        path = self.root / ".npmrc"
        original = path.read_text(encoding="utf-8")
        for value in (
            "registry=https://registry.npmjs.org/\n",
            original + "@scope:registry=https://registry.npmjs.org/\n",
            original + "registry=https://registry.npmjs.org/\n",
            original + "cache=../unverified\n",
        ):
            path.write_text(value, encoding="utf-8")
            self.assert_repository_denied("npm_config_unapproved")

    def test_unknown_dependency_files_and_lockfiles_denied_without_reading(self):
        for name in ("package.json", "package-lock.json", "uv.lock", "requirements-dev.txt",
                     "setup.py", "Pipfile"):
            path = self.root / name
            path.write_text("untrusted content", encoding="utf-8")
            self.assert_repository_denied("dependency_selector_unsupported")
            path.unlink()

    def test_nonempty_evidence_never_admitted_even_consistent(self):
        self.assert_repository_denied("acquisition_unverified", self.write_evidence(graph()))

    def test_evidence_path_boundary_and_timezone_mutations(self):
        for timestamp, reason in (
            ("2026-11-18T23:59:59.999999Z", "acquisition_unverified"),
            ("2026-11-19T01:59:59+02:00", "acquisition_unverified"),
            ("2026-11-19T00:00:00Z", "publication_after_cutoff"),
            ("2026-11-19T00:00:00.000001Z", "publication_after_cutoff"),
            ("2026-11-18T19:00:00-05:00", "publication_after_cutoff"),
        ):
            evidence = graph()
            evidence["nodes"][1]["artifacts"][0]["timestamp"] = timestamp
            self.assert_repository_denied(reason, self.write_evidence(evidence))

    def test_actual_evidence_path_invalid_provenance_and_missing_publication(self):
        evidence = graph()
        evidence["nodes"][1]["artifacts"][0]["provenance"]["redirects"] = ["https://pypi.org/simple"]
        self.assert_repository_denied("provenance_feed_unapproved", self.write_evidence(evidence))
        evidence = graph()
        evidence["nodes"][1]["publication"]["timestamp"] = None
        self.assert_repository_denied("publication_missing_or_ambiguous", self.write_evidence(evidence))

    def test_invalid_missing_duplicate_json_and_symlink_inputs(self):
        path = self.root / "evidence.json"
        path.write_text('{"schema_version": 1, "schema_version": 1, "roots": [], "nodes": []}',
                        encoding="utf-8")
        self.assert_repository_denied("evidence_duplicate_key", path)
        path.write_text("{not json", encoding="utf-8")
        self.assert_repository_denied("evidence_json_invalid", path)
        path.unlink()
        self.assert_repository_denied("input_missing_or_unreadable", path)
        path.symlink_to(self.root / "pyproject.toml")
        self.assert_repository_denied("input_symlink_unsupported", path)

    def test_cli_default_and_denial_structured_safe_output(self):
        success = subprocess.run(["python", "-m", "scripts.package_policy"],
                                 cwd=policy.ROOT, text=True, capture_output=True, check=False)
        self.assertEqual(success.returncode, 1, success.stderr)
        self.assertEqual(json.loads(success.stdout)["reason"], "dependencies_declared_acquisition_unverified")
        evidence = graph()
        evidence["nodes"][0]["publication"]["metadata"]["url"] = (
            "https://user:DO_NOT_ECHO_SECRET@packagefeedproxy.microsoft.io/pypi/simple")
        path = self.write_evidence(evidence)
        failure = subprocess.run(
            ["python", "-m", "scripts.package_policy", "--root", str(self.root), "--evidence", str(path)],
            cwd=policy.ROOT, text=True, capture_output=True, check=False)
        self.assertEqual(failure.returncode, 1)
        self.assertEqual(json.loads(failure.stdout)["reason"], "provenance_feed_unapproved")
        self.assertFalse(json.loads(failure.stdout)["install_approved"])
        self.assertNotIn("DO_NOT_ECHO_SECRET", failure.stdout + failure.stderr)
        self.assertEqual(failure.stderr, "")

    def test_cli_invalid_arguments_never_echo_input(self):
        failure = subprocess.run(
            ["python", "-m", "scripts.package_policy", "--DO_NOT_ECHO_SECRET"],
            cwd=policy.ROOT, text=True, capture_output=True, check=False)
        self.assertEqual(failure.returncode, 1)
        self.assertEqual(json.loads(failure.stdout)["reason"], "cli_arguments_invalid")
        self.assertNotIn("DO_NOT_ECHO_SECRET", failure.stdout + failure.stderr)
        self.assertEqual(failure.stderr, "")


if __name__ == "__main__":
    unittest.main()
