"""Bounded citation formatting adapted from sample agent.py:857-967."""

import json
import re

from .foundry import AgentError, safe_url


def annotation_citations(value):
    result, seen = [], set()

    def visit(item, depth=0):
        if depth > 20:
            raise AgentError("citation_depth_exceeded")
        if isinstance(item, dict):
            if item.get("type") == "url_citation":
                citation = item.get("url_citation", item)
                if not isinstance(citation, dict) or not safe_url(citation.get("url")):
                    raise AgentError("citation_invalid")
                url = citation["url"]
                title = citation.get("title") or url
                if not isinstance(title, str) or any(ord(c) < 32 for c in title):
                    raise AgentError("citation_invalid")
                if url not in seen and len(result) < 20:
                    seen.add(url)
                    result.append((title, url))
            for key, child in item.items():
                if isinstance(child, (dict, list)):
                    visit(child, depth + 1)
                elif key in {"result", "output"} and isinstance(child, str) and child.lstrip().startswith(("{", "[")):
                    if len(child) > 1048576:
                        raise AgentError("citation_payload_too_large")
                    try:
                        parsed = json.loads(child)
                    except (ValueError, RecursionError):
                        continue
                    visit(parsed, depth + 1)
        elif isinstance(item, list):
            for child in item:
                visit(child, depth + 1)
    visit(value)
    return tuple(result)


def append_references(text, citations):
    urls, references = {}, []
    for citation in citations:
        if citation.url in urls or len(urls) >= 20:
            continue
        if not safe_url(citation.url) or any(ord(c) < 32 for c in citation.title):
            raise AgentError("citation_invalid")
        position = len(urls) + 1
        urls[citation.url] = f"[{position}]"
        title = citation.title.replace('"', "'")[:80]
        references.append(f'[{position}]: {citation.url} "{title}"')
    if not urls:
        return text
    # One substitution avoids prefix collisions or replacing generated references.
    pattern = "|".join(re.escape(url) for url in sorted(urls, key=len, reverse=True))
    formatted = re.sub(r"\[([^\]]+)\]\((" + pattern + r")\)",
                       lambda match: match.group(1) + urls[match.group(2)], text)
    formatted = re.sub(pattern, lambda match: urls[match.group()], formatted)
    if not any(marker in formatted for marker in urls.values()):
        formatted = formatted.rstrip() + "\n\nSources: " + " ".join(urls.values())
    return formatted.rstrip() + "\n\n" + "\n".join(references)
