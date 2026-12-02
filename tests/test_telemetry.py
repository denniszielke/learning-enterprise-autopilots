"""Source-level tracing seams; no exporter, SDK imports or network activity."""

from contextlib import contextmanager
import unittest
import sys
from types import ModuleType
from unittest.mock import MagicMock, Mock, patch

from src.program_coordinator import telemetry
from src.program_coordinator.foundry import AgentError


class TelemetryTests(unittest.TestCase):
    def test_traceparent_only_and_no_exception_or_message_content(self):
        span = Mock()
        @contextmanager
        def start(*args, **kwargs):
            yield span
        tracer = Mock()
        tracer.start_as_current_span.side_effect = start
        trace, propagate = Mock(), Mock()
        trace.get_tracer.return_value = tracer
        status, status_code = Mock(), Mock()
        runtime = telemetry.Telemetry(trace, propagate, status, status_code)
        parent = "00-" + "1" * 32 + "-" + "2" * 16 + "-01"
        with self.assertRaisesRegex(RuntimeError, "private-exception"):
            with runtime.request({"traceparent": parent, "baggage": "secret-content",
                                  "Authorization": "secret-token"}):
                with runtime.turn():
                    raise RuntimeError("private-exception")
        propagate.extract.assert_called_once_with({"traceparent": parent})
        kwargs = tracer.start_as_current_span.call_args.kwargs
        self.assertFalse(kwargs["record_exception"])
        self.assertFalse(kwargs["set_status_on_exception"])
        span.record_exception.assert_not_called()
        attrs = [call.args for call in span.set_attribute.call_args_list]
        self.assertEqual(attrs, [
            ("http.request.method", "POST"),
            ("gen_ai.operation.name", "invoke_agent"),
            ("gen_ai.agent.name", "ProgramCoordinationAutopilot")])
        self.assertEqual(status.call_count, 2)
        status.assert_called_with(status_code.ERROR)
        self.assertNotIn("private-exception", str(span.mock_calls))

    def test_invalid_traceparent_cannot_supply_parent_or_baggage(self):
        propagate, trace = Mock(), MagicMock()
        runtime = telemetry.Telemetry(trace, propagate, Mock(), Mock())
        with runtime.request({"traceparent": "untrusted\nvalue"}):
            self.assertIsNone(telemetry._parent.get())
        propagate.extract.assert_not_called()

    def test_optional_exporter_is_disabled_or_admission_and_content_capture_blocked(self):
        self.assertIsNone(telemetry.configure({}))
        with patch.object(telemetry, "require_admission",
                          side_effect=AgentError("sdk_acquisition_unverified")):
            with self.assertRaisesRegex(AgentError, "sdk_acquisition_unverified"):
                telemetry.configure({"APPLICATIONINSIGHTS_CONNECTION_STRING": "fixture"})
        for key, value, reason in (
                ("OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "true", "telemetry_content_capture_denied"),
                ("OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_CLIENT_REQUEST", "Authorization",
                 "telemetry_header_capture_denied")):
            with patch.object(telemetry, "require_admission", side_effect=AssertionError("SDK import")):
                with self.assertRaisesRegex(AgentError, reason):
                    telemetry.configure({"APPLICATIONINSIGHTS_CONNECTION_STRING": "fixture", key: value})

    def test_exporter_uses_actual_emitting_instance_identity_not_project_or_key(self):
        modules = {}
        for name in ("azure", "azure.ai", "azure.ai.projects", "azure.ai.projects.telemetry",
                     "azure.monitor", "azure.monitor.opentelemetry", "azure.identity",
                     "opentelemetry", "opentelemetry.instrumentation",
                     "opentelemetry.instrumentation.httpx", "opentelemetry.trace"):
            modules[name] = ModuleType(name)
        credential = Mock()
        constructor = Mock(return_value=credential)
        modules["azure.identity"].ManagedIdentityCredential = constructor
        modules["azure.identity"].DefaultAzureCredential = Mock(side_effect=AssertionError("fallback"))
        configure = Mock()
        modules["azure.monitor.opentelemetry"].configure_azure_monitor = configure
        modules["azure.ai.projects.telemetry"].AIProjectInstrumentor = Mock()
        modules["opentelemetry.instrumentation.httpx"].HTTPXClientInstrumentor = Mock()
        modules["opentelemetry"].trace = Mock()
        modules["opentelemetry"].propagate = Mock()
        for name in ("SpanKind", "Status", "StatusCode"):
            setattr(modules["opentelemetry.trace"], name, Mock())
        with patch.dict(sys.modules, modules), patch.object(telemetry, "require_admission"), \
                patch.dict(telemetry.os.environ, {}, clear=True):
            runtime = telemetry.configure({
                "APPLICATIONINSIGHTS_CONNECTION_STRING": "InstrumentationKey=fixture",
                "FOUNDRY_AGENT_DEFAULT_INSTANCE_CLIENT_ID": "runtime-instance",
                "AZURE_CLIENT_ID": "unrelated-project-or-local-mi"})
        constructor.assert_called_once_with(client_id="runtime-instance")
        self.assertIs(configure.call_args.kwargs["credential"], credential)
        self.assertEqual(configure.call_args.kwargs["connection_string"], "InstrumentationKey=fixture")
        self.assertIs(runtime.credential, credential)


if __name__ == "__main__":
    unittest.main()
