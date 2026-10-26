#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"

usage() {
  cat >&2 <<'EOF'
Usage: tools/inspect-local-pdf.sh PDF [FORM_ID] [en|fr]

Intake a local CRA PDF into a fresh SQLite database and write a JSON field
description (including candidate identifiers, localized labels, and geometry).
FORM_ID and language are optional source metadata. Without them, the PDF is
still inspected and its evidence remains attached to its content hash; this
does not assign reviewed semantics.
EOF
}

if [[ $# -lt 1 || $# -gt 3 ]]; then
  usage
  exit 2
fi

pdf_path="$(cd -- "$(dirname -- "$1")" && pwd)/$(basename -- "$1")"
form_id=""
language=""
if [[ $# -eq 2 ]]; then
  if [[ "$2" == en || "$2" == fr ]]; then
    language="$2"
  else
    form_id="$2"
  fi
elif [[ $# -eq 3 ]]; then
  form_id="$2"
  language="$3"
fi

if [[ ! -f "$pdf_path" ]]; then
  echo "PDF not found: $pdf_path" >&2
  exit 2
fi
if [[ -n "$language" && "$language" != en && "$language" != fr ]]; then
  echo "Language must be en or fr." >&2
  exit 2
fi
if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required to run the CRA form library." >&2
  exit 127
fi

output_root="${CRA_FORMS_MANUAL_TEST_DIR:-$repo_root/build/manual-test}"
mkdir -p "$output_root"
output_root="$(cd -- "$output_root" && pwd)"
run_dir="$(mktemp -d "$output_root/local-pdf.XXXXXXXX")"
database="$run_dir/intake.sqlite"
artifact_hash="$(sha256sum "$pdf_path" | cut -d ' ' -f 1)"

cd "$repo_root"
intake_args=(--pdf "$pdf_path" --database "$database" --include-static-layout)
if [[ -n "$form_id" ]]; then
  intake_args+=(--form-id "$form_id")
fi
if [[ -n "$language" ]]; then
  intake_args+=(--language "$language")
fi
uv run python -m cra_forms intake-pdf "${intake_args[@]}" \
  > "$run_dir/intake.json"
uv run python -m cra_forms describe-intake \
  --database "$database" --sha256 "$artifact_hash" \
  > "$run_dir/description.json"

cat <<EOF
Intake complete.
PDF SHA-256: $artifact_hash
SQLite database: $database
Intake report: $run_dir/intake.json
Field and geometry report: $run_dir/description.json

Review the field candidates before filling. They remain review-required.
EOF
