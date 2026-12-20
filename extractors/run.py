"""Run every active source in sources.yml with one command.

    python -m extractors.run              # all active sources
    python -m extractors.run --only S04   # one source
    python -m extractors.run --force      # re-parse even if the file is unchanged

A failing source does not stop the others; the exit code is 1 if any source failed.
"""

from __future__ import annotations

import argparse
import importlib
import sys
import traceback

from extractors.common import load_sources


def run_all(only: list[str] | None = None, force: bool = False) -> list[str]:
    """Returns the IDs of the sources that failed."""
    active = [s for s in load_sources() if s["status"] == "active"]
    if only:
        unknown = set(only) - {s["id"] for s in active}
        if unknown:
            raise SystemExit(f"Not an active source: {', '.join(sorted(unknown))}")
        active = [s for s in active if s["id"] in only]

    failed = []
    for source in active:
        print(f"[{source['id']}] {source['name']}")
        try:
            module = importlib.import_module(source["module"])
            if "tables" in source:  # one module serving several tables (e.g. Census S05/S06)
                module.run(force=force, tables=source["tables"])
            else:
                module.run(force=force)
        except Exception:
            traceback.print_exc()
            failed.append(source["id"])
    return failed


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the extractors listed in sources.yml")
    parser.add_argument("--only", nargs="+", metavar="ID", help="source IDs, e.g. S01 S04")
    parser.add_argument("--force", action="store_true", help="re-parse even if unchanged")
    args = parser.parse_args()

    failed = run_all(args.only, args.force)
    if failed:
        print(f"FAILED: {', '.join(failed)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
