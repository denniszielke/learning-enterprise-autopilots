"""Explicit fictional UI fixtures; never a live-data fallback or local datastore."""

from .contracts import load_ontology, require


ENTRIES = [
    {"id": "entry-1", "title": "Peak operations readiness",
     "content": "The checkout team validates service capacity before the peak retail period.",
     "topic": "capacity"},
    {"id": "entry-2", "title": "Checkout dependencies",
     "content": "Checkout depends on inventory availability and the billing service.",
     "topic": "commerce"},
    {"id": "entry-3", "title": "Availability review",
     "content": "The platform team reviews checkout availability targets and recovery exercises.",
     "topic": "readiness"},
    {"id": "entry-4", "title": "Inventory ownership",
     "content": "The inventory team owns stock reconciliation for retail workflows.",
     "topic": "commerce"},
]
TOPICS = [
    {"id": "readiness", "title": "Peak Operations Readiness",
     "description": "Capacity, recovery exercises, and availability targets.",
     "parent": None, "level": 0, "size": 2},
    {"id": "capacity", "title": "Service capacity", "description": "Preparing checkout for peak demand.",
     "parent": "readiness", "level": 1, "size": 1},
    {"id": "commerce", "title": "E-commerce services",
     "description": "Billing, checkout, and inventory dependencies.",
     "parent": None, "level": 0, "size": 2},
]


class DemoBackend:
    mode = "demo"
    config = {"content": {"topic_field": "topic"}, "topic": True, "entity": True}

    def methods(self):
        return ["content"]

    def search(self, method, text, offset, topic=None):
        require(method == "content", "graph_demo_retrieval_unavailable", 409)
        entries = [entry for entry in ENTRIES if
                   (text == "*" or text.lower() in (entry["title"] + " " + entry["content"]).lower())
                   and (topic is None or entry["topic"] == topic)]
        return {"entries": entries[offset:offset + 100], "has_more": False, "offset": offset}

    def topics(self, offset):
        return {"topics": TOPICS[offset:offset + 100], "has_more": False, "offset": offset}

    def ontology(self):
        return load_ontology()
