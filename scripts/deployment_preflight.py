"""Offline, fail-closed azd prerequisite gate; never installs or authenticates."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from scripts.project_config import validate_rbac_environment
from scripts.deployment_auth import ProvisioningError


def validate_environment(env):
    validate_rbac_environment(env)
    required = (
        "AZURE_ENV_NAME", "AZURE_SUBSCRIPTION_ID", "AZURE_LOCATION",
        "AZURE_RESOURCE_GROUP", "FOUNDRY_ACCOUNT_NAME", "AZURE_AI_SEARCH_NAME",
        "AZURE_CONTAINER_REGISTRY_NAME", "CHAT_MODEL_NAME", "CHAT_MODEL_VERSION",
        "CHAT_MODEL_SKU", "EMBEDDING_MODEL_NAME", "EMBEDDING_MODEL_VERSION",
        "EMBEDDING_MODEL_SKU",
    )
    if any(not isinstance(env.get(key), str) or not env[key].strip()
           or "replace" in env[key].lower() or any(c in env[key] for c in "<>${}")
           for key in required):
        raise ValueError("deployment_configuration_missing")
    if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}",
                        env["AZURE_SUBSCRIPTION_ID"]):
        raise ValueError("deployment_subscription_invalid")
    compiler = env.get("AZD_BICEP_TOOL_PATH", "")
    if not compiler or not Path(compiler).is_file() or not os.access(compiler, os.X_OK):
        raise ValueError("deployment_installed_compiler_required")
    if shutil.which("azd") is None:
        raise ValueError("deployment_azd_missing")
    result = subprocess.run([compiler, "--version"], capture_output=True, timeout=10)
    if result.returncode:
        raise ValueError("deployment_compiler_failed")


def main():
    try:
        validate_environment(os.environ)
    except (ValueError, OSError, subprocess.SubprocessError, ProvisioningError) as error:
        reason = str(error) if isinstance(error, (ValueError, ProvisioningError)) else "deployment_preflight_failed"
        print(json.dumps({"status": "failed", "reason": reason}))
        return 1
    print(json.dumps({"status": "validated", "applied": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
