"""Command-line entry point for errata."""

import argparse
import os
from pathlib import Path

from errata.ingest import ingest_file
from errata.init import initialize


def main(argv: list[str] | None = None) -> None:
    """Run an errata command."""
    parser = argparse.ArgumentParser(prog="errata")
    parser.add_argument(
        "--home",
        type=Path,
        default=Path(os.environ.get("ERRATA_HOME", Path.cwd())),
        help="data folder (default: ERRATA_HOME or current directory)",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="create local vaults and sources")
    add = commands.add_parser("add", help="store an original in sources")
    add.add_argument("file", type=Path)

    args = parser.parse_args(argv)
    home: Path = args.home.resolve()
    if args.command == "init":
        initialize(home)
        print(f"Initialized errata at {home}")
    elif args.command == "add":
        result = ingest_file(args.file, home)
        if result.stored_path is not None:
            print(result.stored_path.resolve())
