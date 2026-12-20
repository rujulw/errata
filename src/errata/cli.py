"""Command-line entry point for errata."""

import argparse
from pathlib import Path

from errata.init import initialize
from errata.sources import store_original


def main(argv: list[str] | None = None) -> None:
    """Run an errata command."""
    parser = argparse.ArgumentParser(prog="errata")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="create local vaults and sources")
    init.add_argument("directory", nargs="?", type=Path, default=Path.cwd())
    add = commands.add_parser("add", help="store an original in sources")
    add.add_argument("file", type=Path)
    add.add_argument("directory", nargs="?", type=Path, default=Path.cwd())

    args = parser.parse_args(argv)
    if args.command == "init":
        initialize(args.directory)
        print(f"Initialized errata at {args.directory.resolve()}")
    elif args.command == "add":
        from errata.parsing import write_library_markdown

        stored = store_original(args.file, args.directory / "sources")
        write_library_markdown(stored, args.directory)
        print(stored.resolve())
