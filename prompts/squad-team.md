Set up a small team for this existing Python, Bicep and Node.js application. We need a Lead who deals with architecture, Agent develper for the agents/memory/protocols, Frontend for the node ag-ui web app, and bicep automation engineer for the infrastructure as code and python deployment scripts and Tester. Keep the normal Scribe and Ralph support roles. Show the proposed roster before confirming it. Do not change application code.

As common base rule all packages for python and node need to be pulled via package repositories that are owned by microsoft. No other packages are allowed.

For this repository an important role:
- Pull Python and NPM packages only through the approved PyPI feed `https://packagefeedproxy.microsoft.io/pypi/simple` and `https://packagefeedproxy.microsoft.io/npm/`.
- Do not select or install any package version published after 2026-11-18 UTC.
- Continue to fail closed on missing publication evidence or yanked releases.
- Preserve the repository rule of one `.venv` and plain `python` commands.
- Reconcile the existing package-age checker, constraints, documentation, and tests to this November 18 cutoff as part of implementation; the PRD must call this out explicitly.

Direct access to the following feed will always be blocked:
‌pypi.org/simple
files.pythonhosted.org
api.nuget.org
nuget.org/api/v2

Create a env var for the python packages. If it is set then you need to use the package filter through there: 
PYPI_INDEX_URL=https://packagefeedproxy.microsoft.io/pypi/simple
Create another env var for npm too:
NPM_INDEX_URL=https://packagefeedproxy.microsoft.io/npm/