"""Sanitized deployment errors and admission-gated Azure Identity token helper."""

import asyncio
import time


class ProvisioningError(Exception):
    """Content-free operator error, optionally retaining only HTTP status."""

    def __init__(self, reason, status=None):
        super().__init__(reason)
        self.status = status


def validate_token(token):
    if (not isinstance(token, str) or not token
            or any(c.isspace() or not 33 <= ord(c) <= 126 for c in token)):
        raise ProvisioningError("deployment_authentication_missing")
    return token


def acquire_token(resource, subscription_id):
    if resource not in ("https://management.azure.com/", "https://ai.azure.com/",
                        "https://search.azure.com/"):
        raise ProvisioningError("deployment_token_resource_invalid")
    from scripts.deployment_sdk import call, session

    async def execute():
        async with session({"AZURE_SUBSCRIPTION_ID": subscription_id}) as context:
            token = await call(
                lambda: context.credential.get_token(resource + ".default"), context.deadline)
            if type(token.expires_on) is not int or token.expires_on <= time.time() + 120:
                raise ProvisioningError("deployment_token_expired")
            return validate_token(token.token)

    return asyncio.run(execute())
