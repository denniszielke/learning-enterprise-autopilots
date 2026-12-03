# Approved package setup

Package compliance has three requirements:

1. Use only the repository's configured exact feed URLs.
   - Python metadata/index: `https://packagefeedproxy.microsoft.io/pypi/simple`
   - Python artifacts: that Python feed boundary or
     `https://ms-feed-25.pkgs.visualstudio.com/6f084628-a36d-42cb-934d-057357e379dc/_packaging/49d7402f-07bb-4b18-a9ce-086e6e98a554/pypi/download/`
   - npm: `https://packagefeedproxy.microsoft.io/npm/`
2. Exactly pin every Python dependency with `==` in both `requirements.txt` and
   `pyproject.toml`. Names and versions must match.
3. Before package admission or installation, validate each selected version's
   publication/creation timestamp is earlier than
   `2026-11-20T00:00:00Z` UTC. The entire 2026-11-19 day is allowed; 2026-11-20
   and later are denied.

No package bytes are downloaded by the validator. It reads Simple metadata only
from the exact configured Python endpoint, checks the matching selected
version's upload timestamp, and checks metadata artifact URLs against the
approved boundaries above.

## Shell configuration

From the repository root, activate the repository's single `.venv` through plain
`python` and apply the checked-in package-manager configuration:

```sh
export PATH="$PWD/.venv/bin:$PATH"
export PYPI_INDEX_URL=https://packagefeedproxy.microsoft.io/pypi/simple
export NPM_INDEX_URL=https://packagefeedproxy.microsoft.io/npm/
export PIP_CONFIG_FILE="$PWD/pip.conf"
export PIP_INDEX_URL="$PYPI_INDEX_URL"
export npm_config_registry="$NPM_INDEX_URL"
unset PIP_EXTRA_INDEX_URL PIP_FIND_LINKS PIP_NO_INDEX NPM_CONFIG_REGISTRY
```

`PYPI_INDEX_URL` and `NPM_INDEX_URL` are repository variables rather than native
pip/npm settings. Use `pip.conf` and `.npmrc`; do not add alternate registry
settings.

Use exactly one repository `.venv`, plain `python`, and `python -m pip`. Do not
use `python3`, bare `pip`, or another environment.

## Validation

```sh
python -m scripts.package_policy
python -m unittest discover -s tests -p 'test_package_policy.py' -v
```

A successful result has `approved: true`, `install_approved: true`, and
`dependencies_feed_approved`. It verifies only the three requirements above.
The command performs no installation.

The current selected versions and their approved-feed timestamps are:

| Dependency | Exact version | Earliest selected-version upload time (UTC) |
|---|---:|---|
| ruamel.yaml | 0.19.1 | 2026-07-24T00:11:44Z |
| azure-ai-projects | 2.11.0 | 2026-11-13T03:22:30Z |
| azure-identity | 1.27.0 | 2026-10-26T23:35:07Z |
| azure-mgmt-cognitiveservices | 15.0.0 | 2026-11-13T21:08:06Z |
| azure-keyvault-secrets | 4.12.0 | 2026-10-28T02:36:14Z |
| azure-mgmt-applicationinsights | 4.1.0 | 2026-07-30T03:15:39Z |
| azure-mgmt-authorization | 4.0.0 | 2026-07-27T06:57:38Z |
| azure-mgmt-containerregistry | 10.3.0 | 2026-07-27T06:57:39Z |
| azure-containerregistry | 1.2.0 | 2026-07-27T08:11:52Z |
| azure-storage-blob | 12.31.1 | 2026-10-30T01:46:49Z |
| msgraph-sdk | 1.65.0 | 2026-10-23T00:20:58Z |
| azure-search-documents | 12.2.0b1 | 2026-11-16T20:01:27Z |
| openai | 3.55.1 | 2026-11-18T16:05:20Z |
| aiohttp | 3.14.5 | 2026-10-18T00:59:18Z |
| microsoft-agents-hosting-aiohttp | 1.9.0 | 2026-10-20T01:06:27Z |
| microsoft-agents-hosting-core | 1.9.0 | 2026-10-19T20:19:34Z |
| microsoft-agents-authentication-msal | 1.9.0 | 2026-10-19T22:52:50Z |
| microsoft-agents-activity | 1.9.0 | 2026-10-19T20:05:12Z |
| microsoft-agents-a365-notifications | 2.0.0 | 2026-10-20T20:39:28Z |
| azure-monitor-opentelemetry | 1.8.12 | 2026-11-06T03:05:21Z |
| azure-core-tracing-opentelemetry | 1.0.0b13 | 2026-07-23T18:44:51Z |
| opentelemetry-api | 1.45.2 | 2026-11-05T17:29:08Z |
| opentelemetry-sdk | 1.45.2 | 2026-11-05T17:29:53Z |
| opentelemetry-instrumentation-httpx | 0.66b2 | 2026-11-05T17:38:08Z |
