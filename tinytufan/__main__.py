"""Allow running with `python -m tinytufan`."""

from tinytufan.app.bootstrap import main

if __name__ == "__main__":
    raise SystemExit(main())
