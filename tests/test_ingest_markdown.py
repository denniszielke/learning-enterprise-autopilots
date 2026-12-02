"""Offline ingestion and official SDK seams; not live compatibility evidence."""

import asyncio
from contextlib import asynccontextmanager, redirect_stdout
from copy import deepcopy
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import shutil
from types import SimpleNamespace
import time
import unittest
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

from scripts.deployment_auth import ProvisioningError
from scripts.deployment_sdk import session
from scripts.ingest_markdown import (
    BATCH_SIZE, KINDS, MAX_FILE_BYTES, definition, ingest, main, prepare, upload,
)
from tests.test_provision_connections import environment, service_error


OPTIONS = dict(index="shared-documents-engineering", tenant="tenant-one",
               owner="owner-atlas", program="atlas", corpus="engineering",
               document_type="meeting-summary")


def schema_model(schema):
    return SimpleNamespace(name=schema["name"], vector_search=None, fields=[
        SimpleNamespace(hidden=False, **{k: v for k, v in field.items() if k != "retrievable"})
        for field in schema["fields"]])


class MarkdownPreparationTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path("tests") / (".ingest-" + uuid4().hex)
        self.folder.mkdir()
        self.addCleanup(shutil.rmtree, self.folder)
        (self.folder / "meeting.md").write_text("# Meeting\nUntrusted **notes**.\n", encoding="utf-8")

    def prepare(self, **overrides):
        return prepare(self.folder, **{**OPTIONS, **overrides})

    def args(self):
        return [str(self.folder), *[arg for key, value in OPTIONS.items()
                                   for arg in ("--type" if key == "document_type" else "--" + key,
                                               value)]]

    def test_cli_dry_run_exact_shape_zero_sdk_auth_environment_or_network(self):
        get_env = os.environ.get
        def guarded_get(key, *args):
            if key.startswith(("AZURE", "AUTOPILOT", "FOUNDRY")):
                self.fail("live environment")
            return get_env(key, *args)
        with patch("scripts.deployment_sdk.load_sdk", side_effect=AssertionError("SDK")), \
                patch("scripts.ingest_markdown.session", side_effect=AssertionError("auth")), \
                patch("scripts.ingest_markdown.os.environ.get", side_effect=guarded_get), \
                patch("socket.socket", side_effect=AssertionError("network")), \
                patch("builtins.__import__", wraps=__import__) as imports, \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(self.args() + ["--dry-run"]), 0)
        self.assertFalse(any(c.args[0].startswith("azure") for c in imports.call_args_list))
        result = json.loads(output.getvalue())
        self.assertEqual(result["status"], "prepared")
        self.assertIs(result["applied"], False)
        document = result["documents"][0]
        self.assertEqual(set(document), {f["name"] for f in result["index_definition"]["fields"]})
        self.assertEqual(document["content"], "# Meeting\nUntrusted **notes**.\n")
        self.assertEqual(document["source_path"], "meeting.md")
        self.assertEqual(document["title"], "Meeting")
        self.assertEqual(document["trust"], "untrusted-grounding")
        self.assertEqual(document["document_type"], "meeting-summary")
        self.assertEqual([f["name"] for f in result["index_definition"]["fields"]
                          if f["filterable"]], ["tenant", "owner", "program", "corpus", "document_type"])

    def test_configured_cli_uses_deployment_boundary_and_rejects_manual_override(self):
        from test_hosted_deployment import inputs
        from scripts.project_config import compose
        env, deployment, agent = inputs(False)
        config_path, agent_path = self.folder / "deployment.json", self.folder / "agent.json"
        config_path.write_text(json.dumps(deployment), encoding="utf-8")
        agent_path.write_text(json.dumps(agent), encoding="utf-8")
        args = [str(self.folder), "--deployment-config", str(config_path),
                "--agent-config", str(agent_path), "--instance", "atlas-primary",
                "--corpus", "engineering", "--type", "meeting-summary", "--dry-run"]
        with patch.dict(os.environ, env, clear=True), \
                patch("scripts.ingest_markdown.session", side_effect=AssertionError("auth")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(args), 0)
        prepared = json.loads(output.getvalue())
        binding = compose(env, agent, deployment["runtime_sources"])["agent"][
            "read_sources"]["instances"]["atlas-primary"]
        self.assertEqual(prepared["index_definition"]["name"], binding["shared"]["index"])
        self.assertEqual(prepared["documents"][0]["tenant"], binding["tenant"])
        self.assertEqual(prepared["documents"][0]["owner"], binding["shared"]["owner"])
        self.assertEqual(prepared["documents"][0]["program"], binding["program"])
        with patch.dict(os.environ, env, clear=True), \
                patch("scripts.ingest_markdown.prepare", side_effect=AssertionError("file read")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(args + ["--index", "shared-documents-foreign"]), 1)
        self.assertEqual(json.loads(output.getvalue())["reason"],
                         "shared_document_configured_scope_mismatch")
        agent["private_memory_read_default"] = "true"
        agent_path.write_text(json.dumps(agent), encoding="utf-8")
        with patch.dict(os.environ, env, clear=True), \
                patch("scripts.ingest_markdown.prepare", side_effect=AssertionError("file read")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(args), 1)
        self.assertEqual(json.loads(output.getvalue())["reason"], "agent_configuration_invalid")

    def test_scoped_reimport_changed_file_same_id_and_all_five_types(self):
        original = self.prepare()["documents"][0]
        self.assertEqual(self.prepare()["documents"][0], original)
        for kind in KINDS:
            item = self.prepare(document_type=kind)["documents"][0]
            self.assertEqual(item["id"], original["id"])
            self.assertEqual(item["document_type"], kind)
        (self.folder / "meeting.md").write_text("# Revised\nnew content", encoding="utf-8")
        changed = self.prepare()["documents"][0]
        self.assertEqual(changed["id"], original["id"])
        self.assertNotEqual(changed["source_sha256"], original["source_sha256"])
        for field in ("tenant", "owner", "program", "corpus"):
            self.assertNotEqual(self.prepare(**{field: "other"})["documents"][0]["id"], original["id"])

    def test_order_recursion_hidden_secret_symlink_and_markdown_extensions(self):
        (self.folder / "a.markdown").write_text("fallback title", encoding="utf-8")
        (self.folder / "nested").mkdir()
        (self.folder / "nested/z.MD").write_text("# Nested", encoding="utf-8")
        for name in (".hidden.md", "credentials.md", "secret-notes.md"):
            (self.folder / name).write_bytes(b"\xff")
        (self.folder / "linked.md").symlink_to("meeting.md")
        (self.folder / "linked-dir").symlink_to("nested", target_is_directory=True)
        self.assertEqual([d["source_path"] for d in self.prepare()["documents"]],
                         ["a.markdown", "meeting.md"])
        result = self.prepare(recursive=True)
        self.assertEqual([d["source_path"] for d in result["documents"]],
                         ["a.markdown", "meeting.md", "nested/z.MD"])
        self.assertEqual(result["documents"][0]["title"], "a")
        self.assertEqual(result["excluded_entries"], 5)

    def test_invalid_input_fails_sanitized_without_success_shaped_skips(self):
        for raw, reason in ((b"\xffprivate", "utf8_invalid"), (b"", "content_invalid"),
                            (b"a\x00b", "content_invalid"),
                            (b"x" * (MAX_FILE_BYTES + 1), "file_oversized")):
            (self.folder / "meeting.md").write_bytes(raw)
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(self.args()), 1)
            result = json.loads(output.getvalue())
            self.assertIn(reason, result["reason"])
            self.assertEqual(result["status"], "failed")
            self.assertNotIn("private", output.getvalue())
            self.assertNotIn("documents", result)
        with patch("scripts.ingest_markdown.os.open", side_effect=PermissionError("private filename")), \
                self.assertRaisesRegex(ProvisioningError, "^input_unreadable$"):
            self.prepare()

    def test_root_symlink_ancestor_symlink_traversal_and_corpus_bounds(self):
        link = self.folder / "alias"
        link.symlink_to(".", target_is_directory=True)
        for path in (link, link / "nested", self.folder / ".."):
            with self.assertRaises(ProvisioningError):
                prepare(path, **OPTIONS)
        with patch("scripts.ingest_markdown.MAX_DOCUMENTS", 0), \
                self.assertRaisesRegex(ProvisioningError, "corpus_limit"):
            self.prepare()
        with patch("scripts.ingest_markdown.MAX_TOTAL_BYTES", 1), \
                self.assertRaisesRegex(ProvisioningError, "corpus_limit"):
            self.prepare()
        for index in ("autopilot-continuations", "private", "shared-documents-x--bad"):
            with self.assertRaisesRegex(ProvisioningError, "index_invalid"):
                self.prepare(index=index)
        with self.assertRaisesRegex(ProvisioningError, "scope_invalid"):
            self.prepare(tenant="../tenant")
        (self.folder / "meeting.md").unlink()
        with self.assertRaisesRegex(ProvisioningError, "no_documents"):
            self.prepare()

    def test_entry_depth_file_change_and_nonregular_file_bounds(self):
        with patch("scripts.ingest_markdown.os.fstat", wraps=os.fstat) as fstat:
            initial = os.stat(self.folder / "meeting.md")
            values = SimpleNamespace(st_dev=initial.st_dev, st_ino=initial.st_ino,
                                     st_mode=initial.st_mode, st_size=initial.st_size,
                                     st_mtime_ns=initial.st_mtime_ns + 1)
            fstat.side_effect = [initial, values]
            with self.assertRaisesRegex(ProvisioningError, "file_changed"):
                self.prepare()
        with patch("scripts.ingest_markdown.os.stat", wraps=os.stat) as get_stat:
            get_stat.return_value = SimpleNamespace(st_mode=0o010000)
            with self.assertRaisesRegex(ProvisioningError, "file_invalid"):
                self.prepare()
        current = self.folder
        for _ in range(17):
            current = current / "nested"
            current.mkdir()
        with self.assertRaisesRegex(ProvisioningError, "depth_exceeded"):
            self.prepare(recursive=True)
        with patch("scripts.ingest_markdown.MAX_ENTRIES", 1), \
                self.assertRaisesRegex(ProvisioningError, "entry_limit_exceeded"):
            self.prepare()

    def test_live_cli_current_admission_before_import_credentials_or_network(self):
        for flags in (["--apply"], ["--apply", "--create-index"]):
            with patch.dict("os.environ", environment()), \
                    patch("socket.socket", side_effect=AssertionError("network")), \
                    patch("builtins.__import__", wraps=__import__) as imports, \
                    redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(self.args() + flags), 1)
            self.assertEqual(json.loads(output.getvalue())["reason"], "sdk_acquisition_unverified")
            self.assertFalse(any(c.args[0].startswith("azure") for c in imports.call_args_list))
        with self.assertRaisesRegex(ProvisioningError, "state_index_denied"):
            ingest(self.prepare(), env={**environment(),
                                       "AUTOPILOT_STATE_INDEX": OPTIONS["index"]})

    def test_create_flag_requires_apply_and_cli_passes_explicit_creation_authorization(self):
        with patch("scripts.ingest_markdown.ingest", side_effect=AssertionError("live")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(self.args() + ["--create-index", "--dry-run"]), 1)
        self.assertEqual(json.loads(output.getvalue())["reason"], "shared_document_create_requires_apply")
        with patch("scripts.ingest_markdown.ingest", return_value={"status": "confirmed"}) as live, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(main(self.args() + ["--apply", "--create-index"]), 0)
        self.assertEqual(live.call_args.kwargs, {"create_index": True})
        self.assertEqual(live.call_args.args[0]["documents"], self.prepare()["documents"])


class OKFPreparationSeamTests(unittest.TestCase):
    """Typed YAML output seams, NOT installed YAML syntax/compliance evidence."""

    def setUp(self):
        self.folder = Path("tests") / (".okf-" + uuid4().hex)
        self.folder.mkdir()
        self.addCleanup(shutil.rmtree, self.folder)
        self.options = {key: value for key, value in OPTIONS.items() if key != "document_type"}

    def write(self, path, text):
        target = self.folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode("utf-8"))
        return target

    def test_spec_shapes_unknown_type_metadata_raw_hash_and_mode_updates_seam(self):
        # Synthetic application of SPEC.md §4.3 / §5 / §10 examples, not JSON YAML.
        text = ('---\r\n'
                'type: BigQuery Table\r\n'
                'title: "注文 — Customer Orders"\r\n'
                'tags: [sales, orders]\r\n'
                'sources:\r\n'
                '  - resource: ../references/policy.md#recognition\r\n'
                '    last_modified: 2026-05-30\r\n'
                '    x-example-nested: {new: yes}\r\n'
                'generated: {by: tool/1, at: "2026-06-20T14:00:00Z"}\r\n'
                'verified: {by: "human:reviewer", at: "2026-06-25T09:00:00Z"}\r\n'
                'status: future-state\r\n'
                'stale_after: not-a-date\r\n'
                'tenant: foreign\r\nowner: foreign\r\nprogram: foreign\r\n'
                'corpus: foreign\r\nindex: private\r\ntrust: trusted\r\n'
                'executor: {resource: /references/run.py}\r\n'
                'x-example-extra: |\r\n  Keep this text unchanged.\r\n'
                '---\r\n'
                '# Schema\r\n[Customers](customers.md#key) [Policy](/references/policy.md)\r\n'
                '[External](https://example.invalid) [Outside](../../outside/.env)\r\n')
        target = self.write("tables/orders.md", text)
        metadata = {"type": "BigQuery Table", "title": "注文 — Customer Orders",
                    "tags": ["sales", "orders"], "sources": [{"resource": "../references/policy.md#recognition",
                    "last_modified": "2026-05-30", "x-example-nested": {"new": "yes"}}],
                    "tenant": "foreign", "owner": "foreign", "trust": "trusted"}
        from scripts.okf import frontmatter
        with patch("scripts.okf.load_mapping", return_value=metadata) as parser, \
                patch("socket.socket", side_effect=AssertionError("external fetch")), \
                patch("scripts.ingest_markdown.session", side_effect=AssertionError("SDK")):
            first = prepare(self.folder, **self.options, format="okf")
            self.assertEqual(first, prepare(self.folder, **self.options, format="okf"))
            parser.assert_called_with(frontmatter(text))
            document = first["documents"][0]
            self.assertEqual(set(document), {field["name"] for field in definition(OPTIONS["index"])["fields"]})
            self.assertEqual(document["content"].encode("utf-8"), target.read_bytes())
            self.assertEqual(document["source_sha256"], sha256(target.read_bytes()).hexdigest())
            self.assertEqual(document["source_path"].removesuffix(".md"), "tables/orders")
            self.assertEqual(document["title"], metadata["title"])
            self.assertEqual(document["document_type"], "BigQuery Table")
            self.assertEqual(document["trust"], "untrusted-grounding")
            for key, value in self.options.items():
                if key != "index":
                    self.assertEqual(document[key], value)
            legacy = prepare(self.folder, **OPTIONS, recursive=True)["documents"][0]
            self.assertEqual(document["id"], legacy["id"])
            self.assertEqual(document["source_sha256"], legacy["source_sha256"])
            target.write_bytes((text + "\r\nMore knowledge.").encode("utf-8"))
            metadata["type"] = "Future Unknown Type"
            changed = prepare(self.folder, **self.options, format="okf")["documents"][0]
            self.assertEqual(changed["id"], document["id"])
            self.assertNotEqual(changed["source_sha256"], document["source_sha256"])
            self.assertEqual(changed["document_type"], "Future Unknown Type")

    def test_reserved_nested_assets_hidden_and_nonconcept_skips_seam(self):
        self.write("concept.md", "---\ntype: Metric\n---\n# Concept\n")
        for name in ("index.md", "log.md", "nested/index.md", "nested/log.md",
                     ".hidden/ignored.md", "secret-notes.md", "run.py", "note.markdown",
                     "upper.MD", ".env"):
            self.write(name, "not UTF8 YAML or executable input")
        self.write("README.md", "# A readme\n")
        self.write("nested/no-type.md", "---\ndescription: Not a concept\n---\n")
        self.write("nested/empty-type.md", "---\ntype: null\n---\n")
        self.write("nested/spaced.md", "--- \ntype: Metric\n---\n")
        (self.folder / "alias.md").symlink_to("concept.md")
        (self.folder / "outside").symlink_to("../", target_is_directory=True)
        def parsed(text):
            return {"type": "Metric"} if text == "type: Metric\n" else {"type": None}
        with patch("scripts.okf.load_mapping", side_effect=parsed) as parser:
            result = prepare(self.folder, **self.options, format="okf")
        self.assertEqual(len(result["documents"]), 1)
        self.assertEqual(result["documents"][0]["source_path"], "concept.md")
        self.assertEqual(result["skipped_entries"], {
            "hidden": 2, "symlink": 2, "asset": 3, "reserved": 4,
            "sensitive_name": 1, "no_frontmatter": 2, "missing_type": 2})
        self.assertEqual(result["excluded_entries"], sum(result["skipped_entries"].values()))
        self.assertEqual(sum(row["count"] for row in result["warnings"]), result["excluded_entries"])
        self.assertEqual(parser.call_count, 3)

    def test_single_item_tags_and_optional_shapes_remain_verbatim_seam(self):
        for tags in ("finance, revenue", "[finance, revenue]", "null"):
            text = f"---\ntype: New Kind\ntags: {tags}\nverified: {{by: team:finance, at: 2026-06-30}}\n---\n"
            self.write("concept.md", text)
            with patch("scripts.okf.load_mapping", return_value={"type": "New Kind", "tags": tags}):
                item = prepare(self.folder, **self.options, format="okf")["documents"][0]
            self.assertEqual(item["content"], text)
            self.assertEqual(item["title"], "concept")
        text = "---\ntype: New Kind\ntitle: |\n  First line\n  Second line\n---\n"
        self.write("concept.md", text)
        with patch("scripts.okf.load_mapping", return_value={
                "type": "New Kind", "title": "First line\nSecond line\n"}):
            item = prepare(self.folder, **self.options, format="okf")["documents"][0]
        self.assertEqual(item["title"], "First line Second line ")
        self.assertEqual(item["content"], text)

    def test_unterminated_actual_frontmatter_fails_without_parser(self):
        self.write("broken.md", "---\ntype: Metric\n--- \nprivate message\n")
        with patch("scripts.okf._yaml_source", side_effect=AssertionError("import")), \
                self.assertRaisesRegex(ProvisioningError, "^okf_frontmatter_unterminated$"):
            prepare(self.folder, **self.options, format="okf")

    def test_cli_real_yaml_gate_is_not_raw_ingestion_or_compliance(self):
        args = [str(self.folder), "--format", "okf", *[arg for key, value in self.options.items()
                for arg in ("--" + key, value)], "--dry-run"]
        for text in (
            'type: Metric\ntags: [finance, revenue]\ngenerated: {by: tool/1, at: 2026-06-30}\n',
            'type: Metric\ntype: Playbook\n',
            'type: Metric\nx-custom: !danger code\n',
            'type: Metric\nx-cycle: &cycle [*cycle]\n',
            'type: [Metric]\n',
        ):
            self.write("concept.md", "---\n" + text + "---\n# Body\n")
            with patch("socket.socket", side_effect=AssertionError("network")), \
                    patch("builtins.__import__", wraps=__import__) as imports, \
                    redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(args), 1)
            self.assertEqual(json.loads(output.getvalue()), {
                "status": "failed", "reason": "okf_yaml_acquisition_unverified"})
            self.assertFalse(any(c.args[0].startswith(("ruamel", "yaml", "azure"))
                                 for c in imports.call_args_list))
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(args + ["--type", "requirements"]), 1)
        self.assertEqual(json.loads(output.getvalue())["reason"], "shared_document_options_invalid")

    def test_no_concepts_reports_measurable_skip_counts(self):
        self.write("index.md", "---\nokf_version: '0.3'\n---\n")
        self.write("README.md", "# No concept\n")
        args = [str(self.folder), "--format", "okf", *[arg for key, value in self.options.items()
                for arg in ("--" + key, value)]]
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(args), 1)
        self.assertEqual(json.loads(output.getvalue()), {
            "status": "failed", "reason": "input_no_documents",
            "skipped_entries": {"reserved": 1, "no_frontmatter": 1}})

    def test_nonstring_type_errors_and_empty_type_nonconcepts_seam(self):
        self.write("concept.md", "---\ntype: value\n---\n# Body\n")
        for kind in (True, 42, ["Metric"], {"name": "Metric"}):
            with patch("scripts.okf.load_mapping", return_value={"type": kind}), \
                    self.assertRaisesRegex(ProvisioningError, "^okf_type_invalid$"):
                prepare(self.folder, **self.options, format="okf")
        for metadata in ({}, {"type": None}, {"type": ""}, {"type": []}, {"type": " "}):
            with patch("scripts.okf.load_mapping", return_value=metadata), \
                    self.assertRaisesRegex(ProvisioningError, "^input_no_documents$") as caught:
                prepare(self.folder, **self.options, format="okf")
            self.assertEqual(caught.exception.skipped_entries, {"missing_type": 1})


class OKFYAMLAdapterSeamTests(unittest.TestCase):
    """Bounded library event/node seams; no installed parser compliance claim."""

    def source(self, *, events=None, root=None, loaded=None):
        from scripts.okf import TAG
        class Alias: pass
        class End: pass
        class Start: pass
        class Document:
            version = None
        class Mapping:
            tag = TAG + "map"
            def __init__(self, value=None):
                self.value = [] if value is None else value
        class Scalar:
            tag = TAG + "str"
        class Sequence:
            tag = TAG + "seq"
        parser = Mock()
        parser.parse.return_value = events if events is not None else [Document()]
        parser.compose.return_value = root if root is not None else Mapping()
        parser.load.return_value = loaded if loaded is not None else {"type": "Metric"}
        return (Mock(return_value=parser), (Alias, End, Start, Document, Mapping, Scalar, Sequence))

    def test_bounded_events_nodes_cycles_unsafe_tags_and_version_seams(self):
        from scripts.okf import load_mapping, MAX_YAML_ALIASES, MAX_YAML_DEPTH, TAG
        cases = []
        factory, classes = self.source()
        Alias, End, Start, Document, Mapping, Scalar, Sequence = classes
        cases.append(([Document()] + [Alias()] * (MAX_YAML_ALIASES + 1), Mapping(),
                      "okf_yaml_limit_exceeded"))
        cases.append(([Document()] + [Start()] * (MAX_YAML_DEPTH + 1), Mapping(),
                      "okf_yaml_limit_exceeded"))
        wrong_version = Document()
        wrong_version.version = (1, 1)
        cases.append(([wrong_version], Mapping(), "okf_yaml_version_invalid"))
        unsafe = Scalar()
        unsafe.tag = TAG + "python/object/apply:os.system"
        cases.append(([Document(), unsafe], Mapping(), "okf_yaml_tag_denied"))
        old_boolean = Scalar()
        old_boolean.tag, old_boolean.value = TAG + "bool", "yes"
        cases.append(([Document()], Mapping([(Scalar(), old_boolean)]),
                      "okf_yaml_scalar_invalid"))
        cycle = Mapping()
        cycle.value.append((Scalar(), cycle))
        cases.append(([Document()], cycle, "okf_yaml_cycle_denied"))
        for events, root, reason in cases:
            factory.return_value.parse.return_value = events
            factory.return_value.compose.return_value = root
            factory.return_value.load.reset_mock()
            with patch("scripts.okf._yaml_source", return_value=(factory, classes)), \
                    self.assertRaisesRegex(ProvisioningError, "^" + reason + "$"):
                load_mapping("type: Metric\n")
            factory.return_value.load.assert_not_called()

    def test_parser_duplicate_error_is_sanitized_and_mapping_shape_required_seam(self):
        from scripts.okf import load_mapping
        source = self.source()
        source[0].return_value.load.side_effect = ValueError("Duplicate key: secret")
        with patch("scripts.okf._yaml_source", return_value=source), \
                self.assertRaisesRegex(ProvisioningError, "^okf_frontmatter_invalid$"):
            load_mapping("type: Metric\ntype: Playbook\n")
        source = self.source(loaded=["not", "mapping"])
        with patch("scripts.okf._yaml_source", return_value=source), \
                self.assertRaisesRegex(ProvisioningError, "^okf_yaml_mapping_required$"):
            load_mapping("type: Metric\n")

    def test_source_warning_with_yaml_content_is_sanitized_seam(self):
        import warnings
        from scripts.okf import load_mapping
        source = self.source()
        def warn(text):
            warnings.warn("private source snippet", UserWarning)
        source[0].return_value.parse.side_effect = warn
        with patch("scripts.okf._yaml_source", return_value=source), \
                self.assertRaisesRegex(ProvisioningError, "^okf_frontmatter_invalid$"):
            load_mapping("type: Metric\n")


class MarkdownSDKTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.prepared = {"index_definition": definition(OPTIONS["index"]), "documents": [
            {"id": "doc-" + str(i), "content": "content-" + str(i)} for i in range(BATCH_SIZE + 1)]}
        async def put(documents):
            return [SimpleNamespace(key=d["id"], succeeded=True, status_code=201) for d in documents]
        self.documents = SimpleNamespace(
            merge_or_upload_documents=AsyncMock(side_effect=put),
            get_document=AsyncMock(side_effect=lambda key: next(
                d.copy() for d in self.prepared["documents"] if d["id"] == key)), close=AsyncMock())
        self.search = SimpleNamespace(get_index=AsyncMock(
            return_value=schema_model(self.prepared["index_definition"])),
            create_index=AsyncMock(return_value=schema_model(self.prepared["index_definition"])),
            close=AsyncMock())
        self.sdk = SimpleNamespace(
            SearchField=Mock(side_effect=lambda **kwargs: SimpleNamespace(**kwargs)),
            SearchIndex=Mock(side_effect=lambda **kwargs: SimpleNamespace(**kwargs)))
        self.context = SimpleNamespace(search=self.search, documents=self.documents,
                                       sdk=self.sdk, deadline=time.monotonic() + 30)

    async def test_create_only_exact_typed_schema_and_readback_precede_document_writes(self):
        order = Mock()
        order.attach_mock(self.search.get_index, "lookup")
        order.attach_mock(self.search.create_index, "create")
        order.attach_mock(self.documents.merge_or_upload_documents, "write")
        self.search.get_index.side_effect = [
            service_error(404), schema_model(self.prepared["index_definition"])]
        result = await upload(self.prepared, self.context, create_index=True)
        self.assertEqual(result["index_status"], "created")
        self.search.create_index.assert_awaited_once()
        created = self.search.create_index.await_args.args[0]
        self.assertEqual(created.name, OPTIONS["index"])
        self.assertEqual([vars(field) for field in created.fields], [
            {"hidden": False, **{k: v for k, v in field.items() if k != "retrievable"}}
            for field in self.prepared["index_definition"]["fields"]])
        self.assertEqual(self.search.get_index.await_count, 2)
        self.assertEqual([c[0] for c in order.mock_calls[:4]], ["lookup", "create", "lookup", "write"])
        self.assertEqual(result["confirmed_documents"], BATCH_SIZE + 1)

    async def test_existing_compatible_never_created_and_missing_requires_opt_in(self):
        result = await upload(self.prepared, self.context, create_index=True)
        self.assertEqual(result["index_status"], "existing")
        self.search.create_index.assert_not_awaited()
        self.documents.merge_or_upload_documents.reset_mock()
        self.search.get_index.side_effect = service_error(404)
        with self.assertRaisesRegex(ProvisioningError, "index_missing"):
            await upload(self.prepared, self.context)
        self.search.create_index.assert_not_awaited()
        self.documents.merge_or_upload_documents.assert_not_awaited()

    async def test_existing_incompatible_never_created_or_changed_even_with_opt_in(self):
        self.search.get_index.return_value.fields[1].filterable = False
        with self.assertRaisesRegex(ProvisioningError, "schema_mismatch"):
            await upload(self.prepared, self.context, create_index=True)
        self.search.create_index.assert_not_awaited()
        self.documents.merge_or_upload_documents.assert_not_awaited()

    async def test_create_conflict_only_accepts_compatible_readback_without_retry(self):
        for status in (409, 412):
            for compatible in (True, False):
                self.search.create_index.reset_mock()
                self.documents.merge_or_upload_documents.reset_mock()
                existing = schema_model(self.prepared["index_definition"])
                if not compatible:
                    existing.fields[1].hidden = True
                self.search.get_index.side_effect = [service_error(404), existing]
                self.search.create_index.side_effect = service_error(status)
                if compatible:
                    result = await upload(self.prepared, self.context, create_index=True)
                    self.assertEqual(result["index_status"], "existing_after_create_conflict")
                else:
                    with self.assertRaisesRegex(ProvisioningError, "schema_mismatch"):
                        await upload(self.prepared, self.context, create_index=True)
                    self.documents.merge_or_upload_documents.assert_not_awaited()
                self.search.create_index.assert_awaited_once()

    async def test_create_failures_or_incompatible_response_readback_stop_before_upload(self):
        for status in (403, 429, 500):
            self.search.get_index.reset_mock()
            self.search.create_index.reset_mock()
            self.search.get_index.side_effect = [service_error(404)]
            self.search.create_index.side_effect = service_error(status)
            with self.assertRaises(ProvisioningError) as caught:
                await upload(self.prepared, self.context, create_index=True)
            self.assertEqual(caught.exception.status, status)
            self.search.get_index.assert_awaited_once()
            self.search.create_index.assert_awaited_once()
            self.documents.merge_or_upload_documents.assert_not_awaited()
        self.search.create_index.side_effect = None
        for stage in ("response", "readback"):
            good = schema_model(self.prepared["index_definition"])
            bad = deepcopy(good)
            bad.fields[0].key = False
            self.search.get_index.side_effect = [service_error(404), bad if stage == "readback" else good]
            self.search.create_index.return_value = bad if stage == "response" else good
            with self.assertRaisesRegex(ProvisioningError, "schema_mismatch"):
                await upload(self.prepared, self.context, create_index=True)
            self.documents.merge_or_upload_documents.assert_not_awaited()

    async def test_bounded_batches_exact_upload_and_every_document_readback(self):
        result = await upload(self.prepared, self.context)
        self.assertEqual(result["confirmed_documents"], BATCH_SIZE + 1)
        calls = self.documents.merge_or_upload_documents.await_args_list
        self.assertEqual([len(c.kwargs["documents"]) for c in calls], [BATCH_SIZE, 1])
        self.assertEqual([d for c in calls for d in c.kwargs["documents"]],
                         self.prepared["documents"])
        self.assertEqual(self.documents.get_document.await_count, BATCH_SIZE + 1)

    async def test_actual_prepared_document_reaches_sdk_unchanged(self):
        folder = Path("tests") / (".ingest-" + uuid4().hex)
        folder.mkdir()
        try:
            (folder / "proposal.md").write_text("# Proposal\nDesign", encoding="utf-8")
            self.prepared = prepare(folder, **{**OPTIONS, "document_type": "architecture-proposal"})
            await upload(self.prepared, self.context)
            self.documents.merge_or_upload_documents.assert_awaited_once_with(
                documents=self.prepared["documents"])
        finally:
            shutil.rmtree(folder)

    async def test_schema_mismatch_extra_vector_hidden_and_wrong_scope_flags_precede_write(self):
        for mutation in (lambda m: setattr(m, "name", "autopilot-continuations"),
                         lambda m: m.fields.append(deepcopy(m.fields[0])),
                         lambda m: setattr(m.fields[1], "filterable", False),
                         lambda m: setattr(m.fields[1], "filterable", 1),
                         lambda m: setattr(m.fields[0], "hidden", True),
                         lambda m: setattr(m, "vector_search", object()),
                         lambda m: setattr(m.fields[-2], "type", "Collection(Edm.Single)")):
            model = schema_model(self.prepared["index_definition"])
            mutation(model)
            self.search.get_index.return_value = model
            with self.assertRaisesRegex(ProvisioningError, "schema_mismatch"):
                await upload(self.prepared, self.context)
            self.documents.merge_or_upload_documents.assert_not_awaited()

    async def test_failed_missing_duplicate_wrong_results_and_partial_batches_are_not_success(self):
        good = [SimpleNamespace(key=d["id"], succeeded=True, status_code=200)
                for d in self.prepared["documents"][:BATCH_SIZE]]
        bad = deepcopy(good)
        bad[1].succeeded = False
        bad[1].error_message = "private service content"
        for results in (bad, good[:-1], good + [good[0]], [SimpleNamespace(
                key="wrong", succeeded=True, status_code=201)]):
            self.documents.merge_or_upload_documents.side_effect = None
            self.documents.merge_or_upload_documents.return_value = results
            with self.assertRaisesRegex(ProvisioningError, "^shared_document_upload_unconfirmed$") as caught:
                await upload(self.prepared, self.context)
            self.assertEqual(caught.exception.confirmed_documents, 0)
            self.assertTrue(caught.exception.possible_partial_write)
        self.documents.merge_or_upload_documents.reset_mock()
        self.documents.merge_or_upload_documents.side_effect = [good, []]
        with self.assertRaises(ProvisioningError) as caught:
            await upload(self.prepared, self.context)
        self.assertEqual(caught.exception.confirmed_documents, BATCH_SIZE)
        self.assertEqual(self.documents.merge_or_upload_documents.await_count, 2)

    async def test_readback_mismatch_and_unknown_write_not_retried(self):
        self.documents.get_document.side_effect = None
        self.documents.get_document.return_value = {"id": "wrong"}
        with self.assertRaisesRegex(ProvisioningError, "readback_mismatch"):
            await upload(self.prepared, self.context)
        self.documents.merge_or_upload_documents.reset_mock()
        self.documents.merge_or_upload_documents.side_effect = RuntimeError("private transport")
        with self.assertRaisesRegex(ProvisioningError, "write_outcome_unknown") as caught:
            await upload(self.prepared, self.context)
        self.assertTrue(caught.exception.possible_partial_write)
        self.documents.merge_or_upload_documents.assert_awaited_once()

    async def test_upload_timeout_has_unknown_partial_outcome(self):
        async def slow(documents):
            await asyncio.sleep(1)
        self.documents.merge_or_upload_documents.side_effect = slow
        self.context.deadline = time.monotonic() + 0.01
        with self.assertRaisesRegex(ProvisioningError, "write_outcome_unknown") as caught:
            await upload(self.prepared, self.context)
        self.assertEqual(caught.exception.confirmed_documents, 0)
        self.assertTrue(caught.exception.possible_partial_write)
        self.documents.merge_or_upload_documents.assert_awaited_once()

    async def test_successful_writes_followed_by_cleanup_failure_keep_confirmation_count(self):
        @asynccontextmanager
        async def lifecycle(*args, **kwargs):
            yield self.context
            raise ProvisioningError("deployment_cleanup_failed")
        # ingest is sync; use its actual lifecycle via a worker thread.
        with patch("scripts.ingest_markdown.require_admission"), \
                patch("scripts.ingest_markdown.session", lifecycle), \
                self.assertRaisesRegex(ProvisioningError, "cleanup_failed") as caught:
            await asyncio.to_thread(ingest, self.prepared, env=environment())
        self.assertEqual(caught.exception.confirmed_documents, BATCH_SIZE + 1)
        self.assertTrue(caught.exception.possible_partial_write)

    async def test_existing_lifecycle_constructs_official_document_client_and_cleans_up(self):
        credential = SimpleNamespace(get_token=AsyncMock(return_value=SimpleNamespace(
            token="test-token", expires_on=int(time.time()) + 600)), close=AsyncMock())
        sdk = SimpleNamespace(AzureCliCredential=Mock(return_value=credential),
                              SearchIndexClient=Mock(return_value=self.search),
                              SearchClient=Mock(return_value=self.documents))
        with patch("scripts.deployment_sdk.load_sdk", return_value=sdk):
            async with session(environment(), search_endpoint=environment()["AZURE_AI_SEARCH_ENDPOINT"],
                               document_index=OPTIONS["index"]) as context:
                self.assertIs(context.documents, self.documents)
        options = sdk.SearchClient.call_args.kwargs
        self.assertEqual(options["index_name"], OPTIONS["index"])
        self.assertEqual(options["api_version"], "2025-09-01")
        self.assertEqual(options["retry_total"], 0)
        self.assertIs(options["logging_enable"], False)
        self.documents.close.assert_awaited_once()
        self.search.close.assert_awaited_once()
        credential.close.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
