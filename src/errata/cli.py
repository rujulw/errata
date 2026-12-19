"""Command-line entry point for errata."""

import argparse
from pathlib import Path

from errata.init import initialize


def main(argv: list[str] | None = None) -> None:
    """Run an errata command."""
    parser = argparse.ArgumentParser(prog="errata")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="create local vaults and sources")
    init.add_argument("directory", nargs="?", type=Path, default=Path.cwd())

    args = parser.parse_args(argv)
    if args.command == "init":
        initialize(args.directory)
        print(f"Initialized errata at {args.directory.resolve()}")
