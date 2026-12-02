"""The exact shared Markdown schema, shared by ingestion and read-only retrieval."""

import re

from .foundry import AgentError


FIELDS = ("id", "tenant", "owner", "program", "corpus", "source_path",
          "source_sha256", "title", "document_type", "content", "trust")
KINDS = ("meeting-summary", "requirements", "architecture-proposal",
         "org-chart", "test-specification")


def valid_document_type(value):
    """Open OKF vocabulary; a label is data, never a routing grant."""
    return (isinstance(value, str) and bool(value.strip()) and len(value) <= 512
            and not any(ord(c) < 32 or ord(c) == 127 for c in value))


def definition(index, error=AgentError):
    if (not isinstance(index, str) or not re.fullmatch(
            r"shared-documents-[a-z0-9][a-z0-9-]{0,90}", index)
            or index.endswith("-") or "--" in index):
        raise error("shared_document_index_invalid")
    return {"name": index, "fields": [
        {"name": name, "type": "Edm.String", "key": name == "id",
         "searchable": name in {"title", "content"}, "retrievable": True,
         "filterable": name in {"tenant", "owner", "program", "corpus", "document_type"},
         "sortable": False, "facetable": False}
        for name in FIELDS]}


def confirm_schema(model, expected, error=AgentError):
    try:
        if model.name != expected["name"] or getattr(model, "vector_search", None) is not None:
            raise ValueError
        actual = {}
        for field in model.fields:
            if field.name in actual or field.hidden is not False:
                raise ValueError
            flags = {flag: getattr(field, flag) for flag in
                     ("key", "searchable", "filterable", "sortable", "facetable")}
            if any(type(value) is not bool for value in flags.values()):
                raise ValueError
            actual[field.name] = {
                "name": field.name, "type": field.type, "retrievable": True, **flags}
        if actual != {field["name"]: field for field in expected["fields"]}:
            raise ValueError
    except (AttributeError, TypeError, ValueError):
        raise error("shared_document_schema_mismatch") from None
