"""Loopback-only UI host; stdlib shell, admission-gated cloud reads."""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
import re
import threading
from urllib.parse import parse_qs, urlsplit

from ..program_coordinator.foundry import AgentError
from .contracts import ExplorerError, load_ontology, page, question, require, validate_config
from .sdk import API_VERSION, SDKBackend, load_sdk


ROOT = Path(__file__).resolve().parents[2]
STATIC = Path(__file__).parent / "static"
LOGGER = logging.getLogger(__name__)
METHOD_LABELS = {"content": "Entry search", "entity": "Entity graph",
                 "topic-balanced": "Topic balanced", "topic-diverse": "Topic diverse",
                 "topic-none": "Vector only"}


class UnconfiguredBackend:
    mode = "unconfigured"
    config = {"content": None, "topic": None, "entity": None}

    def methods(self):
        return []

    def search(self, *args):
        raise ExplorerError("graph_search_not_configured", 409)

    def topics(self, *args):
        raise ExplorerError("graph_topics_not_configured", 409)

    def ontology(self):
        return load_ontology()


def dispatch(backend, path: str, params: dict, body: dict | None = None):
    if path == "/api/status":
        return {"mode": backend.mode, "api_version": API_VERSION,
                "methods": [{"id": method, "label": METHOD_LABELS[method]}
                            for method in backend.methods()],
                "topics": bool(backend.config["topic"]),
                "ontology": True,
                "ontology_source": "config/ontology.json",
                "topic_members": bool(backend.config["content"] and
                                      backend.config["content"].get("topic_field"))}
    if path == "/api/topics":
        require(set(params) <= {"offset"}, "graph_parameters_invalid")
        raw = params.get("offset", ["0"])
        require(len(raw) == 1 and raw[0].isdigit(), "graph_page_invalid")
        return backend.topics(page(int(raw[0])))
    if path == "/api/ontology":
        require(not params, "graph_parameters_invalid")
        return backend.ontology()
    if path == "/api/search":
        require(not params and isinstance(body, dict) and {"method", "query"} <= set(body)
                <= {"method", "query", "offset", "topic"}, "graph_request_invalid")
        require(isinstance(body["method"], str), "graph_method_invalid")
        topic = body.get("topic")
        require(topic is None or isinstance(topic, str) and 0 < len(topic) <= 512,
                "graph_topic_filter_invalid")
        return backend.search(body["method"], question(body["query"]),
                              page(body.get("offset", 0)), topic)
    raise ExplorerError("graph_route_not_found", 404)


class ExplorerServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, backend):
        super().__init__(address, Handler)
        self.backend = backend
        self.slots = threading.BoundedSemaphore(4)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, format, *args):
        # Default request logs include user-controlled URLs and corpus queries.
        pass

    def _send(self, status, payload, content_type="application/json"):
        data = payload if isinstance(payload, bytes) else json.dumps(
            payload, ensure_ascii=True, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                         "style-src 'self'; img-src 'self'; connect-src 'self'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(data)

    def _handle(self, post=False):
        acquired = False
        try:
            port = self.server.server_address[1]
            allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
            require(self.headers.get("Host") in allowed, "graph_host_denied", 403)
            origin = self.headers.get("Origin")
            require(origin is None or origin in {f"http://{host}" for host in allowed},
                    "graph_origin_denied", 403)
            require(self.headers.get("Sec-Fetch-Site") != "cross-site", "graph_origin_denied", 403)
            url = urlsplit(self.path)
            if not post and url.path in {"/", "/topics", "/ontology", "/static/app.js",
                                         "/static/styles.css"}:
                asset = ("app.js" if url.path.endswith("app.js") else
                         "styles.css" if url.path.endswith("styles.css") else "index.html")
                mime = {"app.js": "text/javascript", "styles.css": "text/css",
                        "index.html": "text/html"}[asset]
                self._send(200, (STATIC / asset).read_bytes(), mime + "; charset=utf-8")
                return
            require((url.path == "/api/search") == post, "graph_method_not_allowed", 405)
            body = None
            if post:
                require(self.headers.get("Content-Type") == "application/json",
                        "graph_content_type_invalid", 415)
                require(self.headers.get("Transfer-Encoding") is None,
                        "graph_request_invalid")
                length = self.headers.get("Content-Length", "")
                require(length.isdigit() and 0 < int(length) <= 32768,
                        "graph_request_too_large", 413)
                raw = self.rfile.read(int(length))
                require(len(raw) == int(length), "graph_request_invalid")
                try:
                    body = json.loads(raw)
                except (ValueError, UnicodeError):
                    raise ExplorerError("graph_json_invalid") from None
            acquired = self.server.slots.acquire(blocking=False)
            require(acquired, "graph_busy", 429)
            result = dispatch(self.server.backend, url.path, parse_qs(url.query), body)
            self._send(200, result)
        except (ExplorerError, AgentError) as error:
            status = error.status if isinstance(error, ExplorerError) else 503
            LOGGER.warning("graph_request_rejected status=%s", status)
            self._send(status, {"error": str(error)})
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            LOGGER.warning("graph_client_disconnected")
        except Exception as error:
            status = getattr(error, "status_code", None)
            code = {401: "graph_authentication_failed", 403: "graph_authorization_failed",
                    404: "graph_resource_missing", 429: "graph_rate_limited"}.get(
                        status, "graph_service_error")
            LOGGER.error("graph_request_failed status=%s", status if type(status) is int else 500)
            self._send(status if status in {401, 403, 404, 429} else 502, {"error": code})
        finally:
            if acquired:
                self.server.slots.release()

    def do_GET(self):
        self._handle()

    def do_POST(self):
        self._handle(post=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "config/graph-ui.json")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--demo", action="store_true", help="Fictional in-memory data; no SDK/cloud.")
    parser.add_argument("--validate-config", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING)
    try:
        require(1024 <= args.port <= 65535, "graph_port_invalid")
        config = validate_config(json.loads(args.config.read_text(encoding="utf-8")))
        if args.validate_config:
            print(json.dumps({"status": "validated", "bindings": config,
                              "sdk_admitted": False, "api_version": API_VERSION}))
            return 0
        if args.demo:
            from .demo import DemoBackend
            backend = DemoBackend()
        elif any(config.values()):
            sdk = load_sdk()
            endpoint = os.environ.get("AZURE_AI_SEARCH_ENDPOINT")
            require(isinstance(endpoint, str) and re.fullmatch(
                r"https://[a-z0-9][a-z0-9-]{0,58}[a-z0-9]\.search\.windows\.net", endpoint)
                is not None and "--" not in endpoint, "graph_endpoint_invalid")
            backend = SDKBackend(config, endpoint, sdk)
        else:
            backend = UnconfiguredBackend()
        with ExplorerServer(("127.0.0.1", args.port), backend) as server:
            print(f"Graph Explorer ({backend.mode}): http://127.0.0.1:{args.port}", flush=True)
            server.serve_forever()
    except (ExplorerError, AgentError) as error:
        print(json.dumps({"status": "blocked", "reason": str(error)}))
        return 1
    except (OSError, ValueError):
        print(json.dumps({"status": "failed", "reason": "graph_config_or_listener_unavailable"}))
        return 1
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
