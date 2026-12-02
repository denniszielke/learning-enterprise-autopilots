"""Boundaries tested offline; mocks are not SDK import/serialization evidence."""

import asyncio
from contextlib import asynccontextmanager
import json
import os
from types import SimpleNamespace
import time
import unittest
from unittest.mock import AsyncMock, Mock, patch

from scripts.configure_project import configure
from scripts.deployment_auth import ProvisioningError, acquire_token
from scripts.deployment_sdk import call, session
from scripts.provision_memory import DEFAULT_DEFINITION
from tests.test_provision_connections import CONFIG, environment, service_error


class DeploymentLifecycleTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.credential = SimpleNamespace(
            close=AsyncMock(), get_token=AsyncMock(
                return_value=SimpleNamespace(token="test-token", expires_on=int(time.time()) + 600)))
        self.management = SimpleNamespace(close=AsyncMock())
        self.project = SimpleNamespace(close=AsyncMock())
        self.search = SimpleNamespace(close=AsyncMock())
        self.sdk = SimpleNamespace(
            AzureCliCredential=Mock(return_value=self.credential),
            CognitiveServicesManagementClient=Mock(return_value=self.management),
            AIProjectClient=Mock(return_value=self.project),
            SearchIndexClient=Mock(return_value=self.search))

    async def test_admission_precedes_import_or_any_identity_construction(self):
        with patch("scripts.deployment_sdk.require_admission",
                   side_effect=ProvisioningError("sdk_acquisition_unverified")), \
                patch("builtins.__import__", wraps=__import__) as imports:
            with self.assertRaisesRegex(ProvisioningError, "sdk_acquisition_unverified"):
                async with session(environment(), management=True):
                    self.fail("apply reached")
        self.assertFalse(any(c.args[0].startswith("azure") for c in imports.call_args_list))

    async def test_all_audiences_preacquired_with_subscription_scoped_identity_and_cleanup(self):
        env = environment()
        with patch("scripts.deployment_sdk.load_sdk", return_value=self.sdk):
            async with session(env, project_endpoint=env["FOUNDRY_PROJECT_ENDPOINT"],
                               search_endpoint=env["AZURE_AI_SEARCH_ENDPOINT"],
                               management=True) as state:
                self.assertIs(state.management, self.management)
                self.assertEqual([c.args[0] for c in self.credential.get_token.await_args_list], [
                    "https://management.azure.com/.default", "https://ai.azure.com/.default",
                    "https://search.azure.com/.default"])
                self.credential.close.assert_not_awaited()
        self.sdk.AzureCliCredential.assert_called_once_with(
            subscription=env["AZURE_SUBSCRIPTION_ID"], tenant_id="", process_timeout=10)
        for constructor in (self.sdk.CognitiveServicesManagementClient, self.sdk.AIProjectClient,
                            self.sdk.SearchIndexClient):
            self.assertEqual(constructor.call_args.kwargs["retry_total"], 0)
            self.assertIs(constructor.call_args.kwargs["logging_enable"], False)
        for resource in (self.management, self.project, self.search, self.credential):
            resource.close.assert_awaited_once()

    async def test_partial_initialization_and_auth_failure_close_every_initialized_resource(self):
        self.sdk.AIProjectClient.side_effect = RuntimeError("private init error")
        with patch("scripts.deployment_sdk.load_sdk", return_value=self.sdk), \
                self.assertRaisesRegex(ProvisioningError, "initialization_failed"):
            async with session(environment(), management=True,
                               project_endpoint=environment()["FOUNDRY_PROJECT_ENDPOINT"]):
                self.fail("yield after failed init")
        self.credential.close.assert_awaited_once()
        self.management.close.assert_awaited_once()
        self.project.close.assert_not_awaited()
        self.credential.get_token.assert_not_awaited()
        self.sdk.AIProjectClient.side_effect = None
        self.credential.get_token.side_effect = service_error(403)
        with patch("scripts.deployment_sdk.load_sdk", return_value=self.sdk), \
                self.assertRaisesRegex(ProvisioningError, "authorization_failed"):
            async with session(environment(), management=True):
                self.fail("auth failure allowed mutation")
        self.assertEqual(self.credential.close.await_count, 2)

    async def test_cleanup_attempts_later_resources_and_preserves_primary_failure(self):
        self.management.close.side_effect = RuntimeError("private cleanup error")
        with patch("scripts.deployment_sdk.load_sdk", return_value=self.sdk), \
                self.assertRaisesRegex(ProvisioningError, "cleanup_failed"):
            async with session(environment(), management=True):
                pass
        self.credential.close.assert_awaited_once()
        with patch("scripts.deployment_sdk.load_sdk", return_value=self.sdk), \
                self.assertRaisesRegex(ProvisioningError, "configuration_conflict") as caught:
            async with session(environment(), management=True):
                raise ProvisioningError("configuration_conflict")
        self.assertEqual(self.credential.close.await_count, 2)
        self.assertTrue(caught.exception.cleanup_failed)
        self.management.close.side_effect = asyncio.CancelledError()
        with patch("scripts.deployment_sdk.load_sdk", return_value=self.sdk), \
                self.assertRaisesRegex(ProvisioningError, "cleanup_failed"):
            async with session(environment(), management=True):
                pass
        self.assertEqual(self.credential.close.await_count, 3)

    async def test_failed_or_malformed_get_not_missing_and_unknown_writes_not_retried(self):
        for status in (401, 403, 409, 412, 429, 500):
            operation = AsyncMock(side_effect=service_error(status))
            with self.assertRaises(ProvisioningError) as caught:
                await call(operation, time.monotonic() + 30, missing=True)
            self.assertEqual(caught.exception.status, status)
            self.assertNotIn("private", str(caught.exception))
            operation.assert_awaited_once()
        with self.assertRaisesRegex(ProvisioningError, "response_invalid"):
            await call(AsyncMock(return_value=None), time.monotonic() + 30, missing=True)
        self.assertIsNone(await call(AsyncMock(side_effect=service_error(404)),
                                     time.monotonic() + 30, missing=True))
        operation = AsyncMock(side_effect=RuntimeError("private transport failure"))
        with self.assertRaisesRegex(ProvisioningError, "write_outcome_unknown"):
            await call(operation, time.monotonic() + 30, mutation=True)
        operation.assert_awaited_once()

    async def test_deadlines_cancel_slow_writes_and_cleanup_on_cancellation(self):
        async def slow():
            await asyncio.sleep(1)
        with self.assertRaisesRegex(ProvisioningError, "write_outcome_unknown"):
            await call(slow, time.monotonic() + 0.01, mutation=True)
        with patch("scripts.deployment_sdk.load_sdk", return_value=self.sdk):
            async def run():
                async with session(environment(), management=True):
                    raise asyncio.CancelledError
            with self.assertRaises(asyncio.CancelledError):
                await run()
        self.management.close.assert_awaited_once()
        self.credential.close.assert_awaited_once()

    async def test_identity_logging_and_timeout_invalid_before_load(self):
        for env, timeout in (({**environment(), "AZURE_SUBSCRIPTION_ID": "invalid"}, 30),
                             ({**environment(), "AZURE_TENANT_ID": "*"}, 30),
                             ({**environment(), "AZURE_AI_PROJECTS_CONSOLE_LOGGING": "true"}, 30),
                             (environment(), True), (environment(), 121)):
            with patch("scripts.deployment_sdk.load_sdk", side_effect=AssertionError("loaded")), \
                    self.assertRaises(ProvisioningError):
                async with session(env, timeout_seconds=timeout):
                    self.fail("invalid config reached apply")
        with patch.dict(os.environ, {"AZURE_AI_PROJECTS_CONSOLE_LOGGING": "true"}), \
                patch("scripts.deployment_sdk.load_sdk", side_effect=AssertionError("loaded")), \
                self.assertRaisesRegex(ProvisioningError, "content_logging_denied"):
            async with session(environment()):
                self.fail("ambient SDK console logging bypassed validation")

    async def test_repeated_cancellation_during_cleanup_does_not_strand_credentials(self):
        closing = asyncio.Event()
        released = asyncio.Event()
        async def close_project():
            closing.set()
            await released.wait()
        self.project.close.side_effect = close_project
        async def execute():
            async with session(environment(), project_endpoint=environment()["FOUNDRY_PROJECT_ENDPOINT"]):
                pass
        with patch("scripts.deployment_sdk.load_sdk", return_value=self.sdk):
            task = asyncio.create_task(execute())
            await closing.wait()
            task.cancel()
            await asyncio.sleep(0)
            task.cancel()
            released.set()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.project.close.assert_awaited_once()
        self.credential.close.assert_awaited_once()


class UnifiedSDKTests(unittest.TestCase):
    def test_configure_shares_lifecycle_and_invokes_real_apply_helpers_in_order(self):
        calls = []
        async def existing_store(*args):
            calls.append("preflight-memory")
            raise service_error(404)
        context = SimpleNamespace(
            deadline=time.monotonic() + 30,
            project=SimpleNamespace(beta=SimpleNamespace(
                memory_stores=SimpleNamespace(get=existing_store))))
        @asynccontextmanager
        async def lifecycle(*args, **kwargs):
            self.assertTrue(kwargs["management"])
            self.assertEqual(kwargs["project_endpoint"], environment()["FOUNDRY_PROJECT_ENDPOINT"])
            calls.append("open")
            try:
                yield context
            finally:
                calls.append("close")
        async def connections(env, config, state):
            self.assertIs(state, context)
            calls.append("connections")
            return {"applied": True}
        async def memory(payload, state):
            self.assertIs(state, context)
            calls.append("memory")
            return {"applied": True}
        with patch("scripts.configure_project.session", lifecycle), \
                patch("scripts.configure_project.apply_connections", connections), \
                patch("scripts.configure_project.apply_store", memory):
            result = configure(environment(), CONFIG, json.loads(DEFAULT_DEFINITION.read_text()),
                               apply=True)
        self.assertEqual(calls, ["open", "preflight-memory", "connections", "memory", "close"])
        self.assertEqual(result["status"], "confirmed")

    def test_legacy_token_helper_is_admission_gated_and_cannot_use_ambient_sdk(self):
        with self.assertRaisesRegex(ProvisioningError, "sdk_acquisition_unverified"):
            acquire_token("https://ai.azure.com/", environment()["AZURE_SUBSCRIPTION_ID"])


if __name__ == "__main__":
    unittest.main()
