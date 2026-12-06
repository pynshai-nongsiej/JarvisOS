from __future__ import annotations

import argparse
import sys

from .server import serve_stdio


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jarvis-executor")
    parser.add_argument(
        "--stdio",
        action="store_true",
        help="Serve JSON-lines requests on stdin/stdout (Phase 1 transport).",
    )
    args = parser.parse_args(argv)
    if not args.stdio:
        parser.error("Phase 1 supports only --stdio")
    return serve_stdio()


if __name__ == "__main__":
    sys.exit(main())
