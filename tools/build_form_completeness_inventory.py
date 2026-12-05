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
    parser.add_argument("--intake-database", type=Path, default=Path("build/cra-index-intake.sqlite"),
                        help="generic PDF intake database; defaults to the catalog database if absent")
    parser.add_argument("--intake-report", type=Path,
                        default=Path("specs/evidence/cra-index-intake-v13-structural-report.json"),
                        help="per-document report-intake output used for efficient raw-candidate coverage")
    parser.add_argument("--generic-e2e-coverage", type=Path,
                        default=Path("specs/evidence/generic-intake-e2e-coverage.json"),
                        help="source-controlled declarations of generic candidate roundtrip test scope")
    parser.add_argument("--bbox-manifest", type=Path, default=Path("data/layout/bbox/manifest.json"),
                        help="source-pinned bbox imports, including PDFs not yet in the catalog")
    parser.add_argument(
        "--supplemental-database", type=Path, action="append", default=None,
        help="additional current catalog to merge (repeatable; later catalogs replace duplicate form IDs)",
    )
    parser.add_argument("--csv", type=Path, default=Path("specs/evidence/cra-form-completeness.csv"))
    parser.add_argument("--markdown", type=Path, default=Path("specs/cra-form-completeness.md"))
    args = parser.parse_args()
    intake_database = args.intake_database if args.intake_database.exists() else args.database
    supplemental_databases = args.supplemental_database
    if supplemental_databases is None:
        priority_catalog = Path("build/t1-priority-inputs.sqlite")
        supplemental_databases = [priority_catalog] if priority_catalog.exists() else []
    rows, summary = build_inventory(
        args.index, args.catalog_report, args.database, intake_database,
        args.intake_report if args.intake_report.exists() else None,
        tuple(supplemental_databases),
        args.generic_e2e_coverage if args.generic_e2e_coverage.exists() else None,
        args.bbox_manifest if args.bbox_manifest.exists() else None,
    )
    write_inventory(rows, summary, args.csv, args.markdown)
    print(f"Wrote {len(rows)} form rows; {summary['catalogued_form_count']} are catalogued.")


if __name__ == "__main__":
    main()
