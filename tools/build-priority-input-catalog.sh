#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required; install it, then rerun this script from any directory." >&2
  exit 127
fi

target_database="${1:-build/t1-priority-inputs.sqlite}"
target_directory="$(dirname -- "$target_database")"
target_basename="$(basename -- "$target_database")"
mkdir -p -- "$target_directory"
staging_directory="$(mktemp -d -- "$target_directory/.${target_basename}.staging.XXXXXX")"
database="$staging_directory/catalog.sqlite"

cleanup_staging() {
  python - "$staging_directory" <<'PY'
import shutil
import sys

shutil.rmtree(sys.argv[1], ignore_errors=True)
PY
}
trap cleanup_staging EXIT

run_project() {
  env -u VIRTUAL_ENV uv run --project "$repo_root" "$@"
}

for form in t776 t1032 t4sum t4asum t5sum; do
  for language in en fr; do
    source_dir="data/sources/t1-inputs/$form/$language"
    for manifest in "$source_dir"/*.manifest.json; do
      [[ -f "$manifest" ]] || continue
      pdf="${manifest%.manifest.json}.pdf"
      if [[ ! -f "$pdf" ]]; then
        echo "Missing pinned PDF for manifest: $manifest" >&2
        exit 1
      fi
      run_project python -m cra_forms ingest \
        --manifest "$manifest" \
        --pdf "$pdf" \
        --database "$database"
    done
  done
done

# The 2025 federal return is published as the fillable 5000-R package for
# selected provinces and territories. Keep its scope explicit in catalog.
for language in en fr; do
  manifest="data/sources/t1-national/5000-r-fill-25${language:0:1}.manifest.json"
  pdf="${manifest%.manifest.json}.pdf"
  run_project python -m cra_forms ingest \
    --manifest "$manifest" \
    --pdf "$pdf" \
    --database "$database"
done

# Ontario uses its own combined federal/provincial T1 return edition. Keep it
# alongside 5000-R so the priority catalog covers the two acquired 2025 scopes.
for language in en fr; do
  manifest="data/sources/t1-ontario/5006-r-fill-25${language:0:1}.manifest.json"
  pdf="${manifest%.manifest.json}.pdf"
  run_project python -m cra_forms ingest \
    --manifest "$manifest" \
    --pdf "$pdf" \
    --database "$database"
done

run_project python -m cra_forms ingest-layout-profile \
  --profile data/sources/noa/individual-noa-layout-v1.json \
  --database "$database"

run_project python - "$database" <<'PY'
import sqlite3
import sys

database = sys.argv[1]
with sqlite3.connect(database) as db:
    integrity = db.execute("PRAGMA quick_check").fetchone()[0]
    violations = db.execute("PRAGMA foreign_key_check").fetchall()
    profiles = db.execute("SELECT count(*) FROM document_layout_profiles").fetchone()[0]
    forms = db.execute("SELECT count(*) FROM forms").fetchone()[0]
    artifacts = db.execute("SELECT count(*) FROM artifacts").fetchone()[0]
    federal_return_artifacts = db.execute(
        "SELECT count(*) FROM artifacts a JOIN editions e USING(edition_id) "
        "WHERE e.form_id='5000-R' AND e.edition_id='5000-R-2025-select-provinces'"
    ).fetchone()[0]
    federal_return_mapped = db.execute(
        "SELECT count(*) FROM semantic_fields WHERE form_id='5000-R' AND normalization_status='candidate'"
    ).fetchone()[0]
    federal_return_capabilities = db.execute(
        "SELECT count(*) FROM edition_capabilities c JOIN editions e USING(edition_id) "
        "WHERE e.form_id='5000-R' AND c.status='supported' AND c.capability IN ('read','fill')"
    ).fetchone()[0]
    ontario_return_artifacts = db.execute(
        "SELECT count(*) FROM artifacts a JOIN editions e USING(edition_id) "
        "WHERE e.form_id='5006-R'"
    ).fetchone()[0]
    ontario_return_capabilities = db.execute(
        "SELECT count(*) FROM edition_capabilities c JOIN editions e USING(edition_id) "
        "WHERE e.form_id='5006-R' AND c.status='supported' AND c.capability IN ('read','fill')"
    ).fetchone()[0]
    summary_capabilities = {
        form_id: db.execute(
            "SELECT count(*) FROM edition_capabilities c JOIN editions e USING(edition_id) "
            "WHERE e.form_id=? AND c.status='supported' AND c.capability IN ('read','fill')",
            (form_id,),
        ).fetchone()[0]
        for form_id in ('T4SUM', 'T4ASUM', 'T5SUM')
    }
    noa_fields = db.execute(
        "SELECT count(*) FROM document_layout_fields WHERE profile_id='T1-NOA-INDIVIDUAL'"
    ).fetchone()[0]
if integrity != "ok" or violations:
    raise SystemExit(f"catalog validation failed: integrity={integrity}, foreign_keys={len(violations)}")
if profiles != 1 or noa_fields == 0:
    raise SystemExit(f"layout profile validation failed: profiles={profiles}, NOA_fields={noa_fields}")
if forms != 7 or artifacts != 14 or federal_return_artifacts != 2 or ontario_return_artifacts != 2:
    raise SystemExit(
        f"priority catalog coverage failed: forms={forms}, artifacts={artifacts}, "
        f"5000-R artifacts={federal_return_artifacts}, 5006-R artifacts={ontario_return_artifacts}"
    )
if federal_return_mapped != 268 or federal_return_capabilities != 4 or ontario_return_capabilities != 4:
    raise SystemExit(
        f"2025 5000-R support failed: semantic_fields={federal_return_mapped}, "
        f"supported_capabilities={federal_return_capabilities}; "
        f"5006-R supported_capabilities={ontario_return_capabilities}"
    )
if summary_capabilities != {'T4SUM': 4, 'T4ASUM': 4, 'T5SUM': 4}:
    raise SystemExit(f"employer summary read/fill capability check failed: {summary_capabilities}")
print("Catalog validation passed")
PY

run_project python - "$database" "$target_database" <<'PY'
import os
import sys

os.replace(sys.argv[1], sys.argv[2])
print(f"Catalog is valid: {sys.argv[2]}")
PY
