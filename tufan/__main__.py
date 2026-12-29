"""Allow running with `python -m tufan`."""

from tufan.app.bootstrap import main

if __name__ == "__main__":
    raise SystemExit(main())
