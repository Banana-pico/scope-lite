"""Module entry point (`python -m scopelite`)."""

from __future__ import annotations

import sys

from scopelite.app import run


def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()
