from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from .config import Settings
from .storage.db import Database


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jarvis-admin", description="JARVIS OS data tools")
    sub = parser.add_subparsers(dest="command", required=True)

    backup = sub.add_parser("backup", help="Copy the database with VACUUM INTO")
    backup.add_argument("--output", required=True, type=Path)

    ink = sub.add_parser("wipe", help="Delete all local user data")
    ink.add_argument("--yes", action="store_true", help="Confirm irreversible deletion")

    sub.add_parser("migrate", help="Apply pending migrations and report the schema versions")
    return parser


async def _run(args: argparse.Namespace) -> int:
    settings = Settings()
    db = Database(settings.database)
    await db.connect()
    try:
        if args.command == "backup":
            target = await db.backup(args.output)
            print(target)
            return 0
        if args.command == "wipe":
            if not args.yes:
                print("Refusing to wipe without --yes", file=sys.stderr)
                return 2
            await db.wipe()
            print("All local user data deleted.")
            return 0
        if args.command == "migrate":
            versions = await db.schema_versions()
            print("Schema versions:", ", ".join(str(version) for version in versions) or "none")
            return 0
    finally:
        await db.close()
    return 1


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    return asyncio.run(_run(args))


if __name__ == "__main__":
    sys.exit(main())
