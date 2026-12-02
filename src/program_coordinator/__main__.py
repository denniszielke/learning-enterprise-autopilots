"""Sample-compatible package entrypoint: authenticated Activity host, not CLI."""

from .activity_host import main

if __name__ == "__main__":
    raise SystemExit(main())
