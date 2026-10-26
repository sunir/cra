#!/usr/bin/env python3
"""Create the all-indexed-form completeness table from pinned evidence."""

import argparse
from pathlib import Path

from cra_forms.progress_report import build_inventory, write_inventory


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=Path, default=Path("specs/evidence/discovery-cra-form-index.json"))
    parser.add_argument("--catalog-report", type=Path, default=Path("build/catalog-report.json"))
    parser.add_argument("--database", type=Path, default=Path("build/catalog.sqlite"))
    parser.add_argument("--csv", type=Path, default=Path("specs/evidence/cra-form-completeness.csv"))
    parser.add_argument("--markdown", type=Path, default=Path("specs/cra-form-completeness.md"))
    args = parser.parse_args()
    rows, summary = build_inventory(args.index, args.catalog_report, args.database)
    write_inventory(rows, summary, args.csv, args.markdown)
    print(f"Wrote {len(rows)} form rows; {summary['catalogued_form_count']} are catalogued.")


if __name__ == "__main__":
    main()
