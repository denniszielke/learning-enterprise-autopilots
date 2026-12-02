"""Mutate snapshots of the real corpus; no duplicate bundles or temporary files."""

import json
import unittest

from scripts.validate_contoso_corpus import (
    ROOT, LINK, read_bundle, split_concept, validate_documents,
)


class ContosoCorpusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.artifacts = read_bundle(ROOT / "data/contoso-okf")

    def setUp(self):
        self.documents = dict(self.artifacts)

    def assert_rejected(self, path, message):
        report = validate_documents(self.documents)
        self.assertEqual(report["status"], "failed")
        self.assertTrue(any(path in error and message in error
                            for error in report["errors"]), report["errors"])

    def test_authored_bundle_meets_contract(self):
        report = validate_documents(self.documents)
        self.assertEqual(report["errors"], [], report)
        self.assertEqual(report["connected_concepts"], report["concepts"])
        self.assertGreaterEqual(report["body_words"]["minimum"], 220)

    def test_missing_entity_breaks_actual_navigation_and_sources(self):
        del self.documents["I01.md"]
        self.assert_rejected("D06.md", "unresolved target I01.md")
        self.assert_rejected("index.md", "unresolved target I01.md")

    def test_broken_body_link_is_not_hidden_by_other_valid_links(self):
        self.documents["A01.md"] = self.documents["A01.md"].replace(
            "(P01.md)", "(missing-person.md)", 1)
        self.assert_rejected("A01.md", "unresolved target missing-person.md")

    def test_single_entity_reference_fails_even_with_long_body(self):
        metadata, body = split_concept(self.documents["A01.md"])
        body = LINK.sub(lambda match: match[0] if match[2] == "P01.md"
                        else match[1], body)
        self.documents["A01.md"] = "---\n" + json.dumps(metadata) + "\n---\n" + body
        self.assert_rejected("A01.md", "fewer than two distinct other entity")

    def test_duplicate_frontmatter_keys_fail_closed(self):
        self.documents["C02.md"] = self.documents["C02.md"].replace(
            '{"type":"Change"', '{"type":"Document","type":"Change"', 1)
        self.assert_rejected("C02.md", "duplicate JSON key")

    def test_malformed_type_is_rejected_without_parser_crash(self):
        self.documents["C02.md"] = self.documents["C02.md"].replace(
            '"type":"Change"', '"type":[]', 1)
        self.assert_rejected("C02.md", "nonempty canonical type required")

    def test_body_depth_is_checked_after_metadata(self):
        metadata, _ = split_concept(self.documents["Q01.md"])
        self.documents["Q01.md"] = "---\n" + json.dumps(metadata) + "\n---\n# Contoso\n"
        self.assert_rejected("Q01.md", "substantive body too short")

    def test_source_footnote_and_canonical_name_are_checked(self):
        self.documents["D06.md"] = self.documents["D06.md"].replace(
            "[^billing]: [Duplicate Settlement]", "[Duplicate Settlement]")
        self.assert_rejected("D06.md", "undefined source-footnote billing")
        self.documents["A01.md"] = self.documents["A01.md"].replace(
            "[Mara Venn](P01.md)", "[Wrong Owner](P01.md)")
        self.assert_rejected("A01.md", "display name 'Wrong Owner' mismatches P01.md")

    def test_resolvable_footnote_cannot_point_at_a_different_source(self):
        self.documents["D06.md"] = self.documents["D06.md"].replace(
            "[^billing]: [Duplicate Settlement](I01.md)",
            "[^billing]: [Mara Venn](P01.md)")
        self.assert_rejected("D06.md", "source-footnote target disagrees with metadata billing")


if __name__ == "__main__":
    unittest.main()
