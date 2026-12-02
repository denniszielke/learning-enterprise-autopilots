"""Opt-in sample telemetry with content/credential capture explicitly disabled."""

from contextlib import contextmanager
from contextvars import ContextVar
import re
import os

from .foundry import AgentError
from .sdk_runtime import require_admission


_parent = ContextVar("activity_trace_parent", default=None)


class Telemetry:
    def __init__(self, trace, propagate, status, status_code, span_kind=None, credential=None):
        self.trace, self.propagate = trace, propagate
        self.status, self.status_code = status, status_code
        self.span_kind = span_kind
        self.credential = credential

    async def cleanup(self, _app=None):
        if self.credential is not None:
            try:
                # Flush while the ingestion credential is still usable. This
                # method is called after active turns have stopped.
                if self.trace.get_tracer_provider().force_flush(timeout_millis=5000) is False:
                    raise AgentError("telemetry_flush_unconfirmed")
            finally:
                self.credential.close()
                self.credential = None

    @contextmanager
    def request(self, headers):
        value = headers.get("traceparent", "")
        # Propagate trace IDs only, never baggage or untrusted source attributes.
        parent = (self.propagate.extract({"traceparent": value}) if re.fullmatch(
            r"00-[0-9a-f]{32}-[0-9a-f]{16}-[0-9a-f]{2}", value) else None)
        token = _parent.set(parent)
        try:
            with self.trace.get_tracer(__name__).start_as_current_span(
                    "POST Activity messages", context=parent, record_exception=False,
                    set_status_on_exception=False,
                    **({"kind": self.span_kind.SERVER} if self.span_kind else {})) as span:
                span.set_attribute("http.request.method", "POST")
                try:
                    yield span
                except BaseException:
                    span.set_status(self.status(self.status_code.ERROR))
                    raise
        finally:
            _parent.reset(token)

    @contextmanager
    def turn(self):
        with self.trace.get_tracer(__name__).start_as_current_span(
                "invoke_agent ProgramCoordinationAutopilot", context=_parent.get(),
                record_exception=False, set_status_on_exception=False) as span:
            span.set_attribute("gen_ai.operation.name", "invoke_agent")
            span.set_attribute("gen_ai.agent.name", "ProgramCoordinationAutopilot")
            try:
                yield
            except BaseException:
                span.set_status(self.status(self.status_code.ERROR))
                raise


def configure(environ):
    connection = (environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING")
                  or environ.get("ApplicationInsights__ConnectionString"))
    if not connection:
        return None
    if environ.get("OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "false").lower() != "false":
        raise AgentError("telemetry_content_capture_denied")
    if any(key.startswith("OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS") and value
           for key, value in environ.items()):
        raise AgentError("telemetry_header_capture_denied")
    require_admission()
    credential = None
    try:
        from azure.ai.projects.telemetry import AIProjectInstrumentor
        from azure.monitor.opentelemetry import configure_azure_monitor
        from azure.identity import ManagedIdentityCredential, DefaultAzureCredential
        from opentelemetry import propagate, trace
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
        from opentelemetry.trace import SpanKind, Status, StatusCode
        os.environ["OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT"] = "false"
        client_id = environ.get("FOUNDRY_AGENT_DEFAULT_INSTANCE_CLIENT_ID")
        # The actual emitting instance, not the project MI or an instrumentation
        # key, authenticates ingestion when DisableLocalAuth is true.
        credential = (ManagedIdentityCredential(client_id=client_id) if client_id
                      else DefaultAzureCredential())
        configure_azure_monitor(connection_string=connection, credential=credential,
                                sampling_ratio=1.0)
        AIProjectInstrumentor().instrument()
        HTTPXClientInstrumentor().instrument()
    except Exception:
        if credential is not None:
            credential.close()
        raise AgentError("telemetry_configuration_failed") from None
    return Telemetry(trace, propagate, Status, StatusCode, SpanKind, credential)
