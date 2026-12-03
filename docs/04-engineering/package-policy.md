# Package-policy contract

The validator uses Python 3.11+ and the standard library. It downloads no package
artifacts and performs no installation.

## Exact contract

1. `pip.conf` must select the exact Python index
   `https://packagefeedproxy.microsoft.io/pypi/simple`, and `.npmrc` must select
   the exact npm feed `https://packagefeedproxy.microsoft.io/npm/`. Python
   artifact URLs returned by metadata may use only that Python feed boundary or
   the exact configured prefix
   `https://ms-feed-25.pkgs.visualstudio.com/6f084628-a36d-42cb-934d-057357e379dc/_packaging/49d7402f-07bb-4b18-a9ce-086e6e98a554/pypi/download/`.
2. Every dependency in `pyproject.toml` and `requirements.txt` must use an exact
   `name==version` pin. The two ordered selections must match.
3. Before admission or installation, the validator fetches Simple JSON metadata
   from the configured Python endpoint and requires at least one matching
   selected-version upload timestamp earlier than
   `2026-11-20T00:00:00Z` UTC. The reported publication time is the earliest
   matching upload time. A timestamp on November 19 is permitted; a timestamp
   on or after November 20 is denied.

These are the only compliance conditions. The checker intentionally does not
evaluate yanked state, hashes or signatures, dependency graphs, build metadata,
transitive completeness, caches, alternate manifests, lockfiles, scoped
registries, arbitrary lockfile URLs, or redirect-chain provenance.

## Inputs and diagnostics

The default inputs are `pyproject.toml`, `requirements.txt`, `pip.conf`, and
`.npmrc`. `constraints.txt` adds no independent selections. The validator
ignores unrelated dependency files.

Run:

```sh
python -m scripts.package_policy
```

The CLI emits fixed-reason JSON and returns zero only when the contract is
satisfied. A successful response includes:

```json
{
  "approved": true,
  "install_approved": true,
  "reason": "dependencies_feed_approved"
}
```

The success response also lists the aligned pins and selected publication times.
This policy result is not a package download or installation operation.

## Focused tests

```sh
python -m unittest discover -s tests -p 'test_package_policy.py' -v
```

The tests cover approved feed boundaries, exact pin alignment, the UTC cutoff,
metadata matching, missing selected-version evidence, and removal of retired
checks. Network behavior is tested with metadata mocks; the live CLI performs
metadata-only requests to the configured feed.
