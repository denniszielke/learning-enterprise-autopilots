"""Admission-gated official SDK lifecycle for explicit deployment operations."""

import asyncio
from contextlib import asynccontextmanager
import math
import os
import re
import time
from types import SimpleNamespace

from scripts.deployment_auth import ProvisioningError, validate_token


def require_admission():
    from scripts.package_policy import check_repository

    if not check_repository()["install_approved"]:
        raise ProvisioningError("sdk_acquisition_unverified")


def validate_identity(env):
    subscription = env.get("AZURE_SUBSCRIPTION_ID")
    pattern = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
    if not isinstance(subscription, str) or not re.fullmatch(pattern, subscription):
        raise ProvisioningError("deployment_subscription_invalid")
    tenant = env.get("AZURE_TENANT_ID", "")
    if not isinstance(tenant, str) or (tenant and not re.fullmatch(pattern, tenant)):
        raise ProvisioningError("deployment_tenant_invalid")
    for logging in (env.get("AZURE_AI_PROJECTS_CONSOLE_LOGGING", "false"),
                    os.environ.get("AZURE_AI_PROJECTS_CONSOLE_LOGGING", "false")):
        if not isinstance(logging, str) or logging.lower() != "false":
            raise ProvisioningError("deployment_content_logging_denied")
    return subscription, tenant


def deadline_for(seconds):
    if (type(seconds) not in (int, float) or not math.isfinite(seconds)
            or not 0 < seconds <= 120):
        raise ProvisioningError("deployment_timeout_invalid")
    return time.monotonic() + seconds


def load_sdk():
    require_admission()
    try:
        from azure.ai.projects.aio import AIProjectClient
        from azure.ai.projects.models import MemoryStoreDefaultDefinition, MemoryStoreDefaultOptions
        from azure.identity.aio import AzureCliCredential
        from azure.mgmt.cognitiveservices.aio import CognitiveServicesManagementClient
        from azure.mgmt.cognitiveservices.models import (
            AADAuthTypeConnectionProperties, ManagedIdentityAuthTypeConnectionProperties,
            ConnectionPropertiesV2BasicResource,
        )
        from azure.search.documents.indexes.aio import SearchIndexClient
        from azure.search.documents.aio import SearchClient
        from azure.search.documents.indexes.models import SearchField, SearchIndex
    except ImportError:
        raise ProvisioningError("deployment_sdk_missing") from None
    return SimpleNamespace(**locals())


async def call(operation, deadline, *, missing=False, mutation=False, empty=False):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ProvisioningError("deployment_deadline_exceeded")
    try:
        async with asyncio.timeout(remaining):
            result = await operation()
        if time.monotonic() >= deadline:
            raise TimeoutError
        if result is None and not empty:
            raise ProvisioningError("deployment_response_invalid")
        return result
    except asyncio.CancelledError:
        raise
    except TimeoutError:
        raise ProvisioningError("deployment_write_outcome_unknown" if mutation else
                                "deployment_deadline_exceeded") from None
    except ProvisioningError:
        raise
    except Exception as error:
        status = getattr(error, "status_code", None)
        status = status if type(status) is int else None
        if status == 404 and missing:
            return None
        reason = {401: "deployment_authentication_failed",
                  403: "deployment_authorization_failed",
                  409: "deployment_configuration_conflict",
                  412: "deployment_configuration_conflict",
                  429: "deployment_rate_limited"}.get(
                      status, "deployment_write_outcome_unknown" if mutation else
                      "deployment_sdk_failed")
        raise ProvisioningError(reason, status) from None


async def _close(resources):
    failed = False
    for resource in reversed(resources):
        try:
            async with asyncio.timeout(5):
                await resource.close()
        except (Exception, asyncio.CancelledError):
            failed = True
    if failed:
        raise ProvisioningError("deployment_cleanup_failed")


async def _finish_cleanup(resources):
    cleanup = asyncio.create_task(_close(resources))
    cancelled = False
    while not cleanup.done():
        try:
            await asyncio.shield(cleanup)
        except asyncio.CancelledError:
            cancelled = True
        except ProvisioningError:
            break
    if cancelled:
        # Observe cleanup errors even while propagating cancellation.
        if not cleanup.cancelled():
            cleanup.exception()
        raise asyncio.CancelledError
    cleanup.result()


@asynccontextmanager
async def session(env=None, *, project_endpoint=None, search_endpoint=None,
                  management=False, timeout_seconds=30, document_index=None,
                  search_api_version=None):
    env = os.environ if env is None else env
    subscription, tenant = validate_identity(env)
    deadline = deadline_for(timeout_seconds)
    # No credential, SDK import or transport construction precedes admission.
    sdk = load_sdk()
    resources = []
    primary_error = None
    try:
        credential = sdk.AzureCliCredential(subscription=subscription, tenant_id=tenant,
                                             process_timeout=10)
        resources.append(credential)
        state = SimpleNamespace(sdk=sdk, credential=credential, deadline=deadline)
        options = {"retry_total": 0, "connection_timeout": 10, "read_timeout": 10,
                   "logging_enable": False}
        scopes = []
        if management:
            state.management = sdk.CognitiveServicesManagementClient(
                credential=credential, subscription_id=subscription,
                api_version="2025-06-01", **options)
            resources.append(state.management)
            scopes.append("https://management.azure.com/.default")
        if project_endpoint:
            state.project = sdk.AIProjectClient(endpoint=project_endpoint,
                                               credential=credential, **options)
            resources.append(state.project)
            scopes.append("https://ai.azure.com/.default")
        if search_endpoint:
            state.search = sdk.SearchIndexClient(endpoint=search_endpoint,
                                                credential=credential, **options,
                                                **({"api_version": "2025-09-01"}
                                                   if document_index is not None else
                                                   {"api_version": search_api_version}
                                                   if search_api_version else {}))
            resources.append(state.search)
            if document_index is not None:
                state.documents = sdk.SearchClient(
                    endpoint=search_endpoint, index_name=document_index,
                    credential=credential, api_version="2025-09-01", **options)
                resources.append(state.documents)
            scopes.append("https://search.azure.com/.default")
        # Acquire every required audience before the caller can mutate anything.
        for scope in scopes:
            token = await call(lambda: credential.get_token(scope), deadline)
            validate_token(token.token)
            if type(token.expires_on) is not int or token.expires_on <= time.time() + 120:
                raise ProvisioningError("deployment_token_expired")
        yield state
    except BaseException as error:
        if isinstance(error, (ProvisioningError, asyncio.CancelledError, KeyboardInterrupt)):
            primary_error = error
            raise
        primary_error = ProvisioningError("deployment_sdk_initialization_failed")
        raise primary_error from None
    finally:
        try:
            await _finish_cleanup(resources)
        except ProvisioningError:
            if primary_error is None:
                raise
            primary_error.cleanup_failed = True
