#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"

usage() {
  cat >&2 <<'EOF'
Usage: tools/roundtrip-local-pdf.sh PDF_OR_OFFICIAL_CRA_URL VALUES.json [FORM_ID [en|fr]]

VALUES.json contains candidate IDs and string values, for example:
  {"values":{"xfa:00001":"Alex","xfa:00007":"BC"}}

First run tools/inspect-local-pdf.sh to discover candidate IDs. This command
creates a fresh SQLite intake, description, filled PDF, fill report, and
independent readback report under build/manual-test (or
CRA_FORMS_MANUAL_TEST_DIR). Direct PDF URLs must use HTTPS on an official CRA
domain. Official form landing-page URLs are also accepted; the pipeline selects
a PDF from the page automatically unless a direct PDF URL is supplied instead.
Candidate mappings remain review-required.
EOF
}

if [[ $# -lt 2 || $# -gt 4 ]]; then
  usage
  exit 2
fi

source_arg="$1"
source_url=""
source_kind="local_pdf"
pdf_path=""
if [[ "$source_arg" == https://* ]]; then
  source_url="$source_arg"
else
  pdf_path="$(cd -- "$(dirname -- "$source_arg")" && pwd)/$(basename -- "$source_arg")"
fi
values_path="$(cd -- "$(dirname -- "$2")" && pwd)/$(basename -- "$2")"
form_id=""
language=""
if [[ $# -eq 3 ]]; then
  if [[ "$3" == en || "$3" == fr ]]; then
    language="$3"
  else
    form_id="$3"
  fi
elif [[ $# -eq 4 ]]; then
  form_id="$3"
  language="$4"
fi
if [[ ( -z "$source_url" && ! -f "$pdf_path" ) || ! -f "$values_path" ]]; then
  echo "PDF_OR_OFFICIAL_CRA_URL and VALUES.json must be valid." >&2
  exit 2
fi
if [[ -n "$source_url" ]]; then
  source_kind="$(python - "$source_url" <<'PY'
import sys
from urllib.parse import urlparse

url = urlparse(sys.argv[1])
host = (url.hostname or "").casefold()
official = host == "canada.ca" or host.endswith(".canada.ca") or host == "cra-arc.gc.ca" or host.endswith(".cra-arc.gc.ca")
if url.scheme != "https" or not official:
    raise SystemExit("URL must be HTTPS on canada.ca or cra-arc.gc.ca.")
print("direct_pdf" if url.path.casefold().endswith(".pdf") else "landing_page")
PY
)"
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
run_dir="$(mktemp -d "$output_root/roundtrip.XXXXXXXX")"
database="$run_dir/intake.sqlite"
artifact_dir="${CRA_FORMS_ARTIFACT_DIR:-$run_dir/artifacts}"
mkdir -p "$artifact_dir"
artifact_dir="$(cd -- "$artifact_dir" && pwd)"
artifact_hash=""
if [[ -z "$source_url" ]]; then
  artifact_hash="$(sha256sum "$pdf_path" | cut -d ' ' -f 1)"
fi

intake_args=(--database "$database" --include-static-layout --artifact-dir "$artifact_dir")
intake_command="intake-pdf"
if [[ "$source_kind" == "landing_page" ]]; then
  intake_command="intake-cra-page"
  intake_args+=(--url "$source_url")
elif [[ "$source_kind" == "direct_pdf" ]]; then
  intake_args+=(--url "$source_url")
else
  intake_args+=(--pdf "$pdf_path")
fi
if [[ -n "$form_id" ]]; then
  intake_args+=(--form-id "$form_id")
fi
if [[ -n "$language" ]]; then
  intake_args+=(--language "$language")
fi

cd "$repo_root"
uv run --active python -m cra_forms "$intake_command" "${intake_args[@]}" \
  > "$run_dir/intake.json"
if [[ -n "$source_url" ]]; then
  artifact_hash="$(python - "$run_dir/intake.json" <<'PY'
import json
import sys
result = json.load(open(sys.argv[1], encoding="utf-8"))
if result.get("operation") == "intake_cra_page":
    print(result["intake"]["sha256"])
else:
    print(result["sha256"])
PY
)"
  if [[ "$source_kind" == "landing_page" ]]; then
    pdf_path="$artifact_dir/pdf/$artifact_hash.pdf"
  else
    pdf_path="$artifact_dir/$artifact_hash.pdf"
  fi
  if [[ ! -f "$pdf_path" ]]; then
    echo "Downloaded PDF was not retained at its content-addressed path." >&2
    exit 1
  fi
fi
python - "$values_path" "$run_dir/request.json" "$artifact_hash" <<'PY'
import json
import pathlib
import sys

source_path = pathlib.Path(sys.argv[1])
output_path = pathlib.Path(sys.argv[2])
digest = sys.argv[3]
payload = json.loads(source_path.read_text(encoding="utf-8"))
if not isinstance(payload, dict) or set(payload) != {"values"}:
    raise SystemExit('VALUES.json must be an object containing only "values".')
values = payload["values"]
if not isinstance(values, dict) or not values:
    raise SystemExit('VALUES.json "values" must be a non-empty object.')
if any(not isinstance(key, str) or not isinstance(value, str) for key, value in values.items()):
    raise SystemExit('Candidate IDs and values must be strings.')
request = {"schema_version": "1", "template_sha256": digest, "values": values}
output_path.write_text(json.dumps(request, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY
uv run --active python -m cra_forms describe-intake \
  --database "$database" --sha256 "$artifact_hash" \
  > "$run_dir/description.json"
uv run --active python -m cra_forms fill-intake \
  --pdf "$pdf_path" --database "$database" \
  --request "$run_dir/request.json" --output "$run_dir/filled.pdf" \
  > "$run_dir/fill.json"

mapfile -t candidate_ids < <(python - "$values_path" <<'PY'
import json
import sys

for candidate_id in json.load(open(sys.argv[1], encoding="utf-8"))["values"]:
    print(candidate_id)
PY
)
read_args=(--pdf "$run_dir/filled.pdf" --database "$database" --template-sha256 "$artifact_hash")
for candidate_id in "${candidate_ids[@]}"; do
  read_args+=(--field "$candidate_id")
done
uv run --active python -m cra_forms read-intake "${read_args[@]}" \
  > "$run_dir/readback.json"

python - "$values_path" "$run_dir/fill.json" "$run_dir/readback.json" \
  "$artifact_hash" "$run_dir" "$source_arg" "$source_kind" "$run_dir/intake.json" <<'PY'
import json
import pathlib
import sys

values_path, fill_path, readback_path = map(pathlib.Path, sys.argv[1:4])
digest = sys.argv[4]
run_dir = pathlib.Path(sys.argv[5])
source = sys.argv[6]
source_kind = sys.argv[7]
intake_path = pathlib.Path(sys.argv[8])
expected = json.loads(values_path.read_text(encoding="utf-8"))["values"]
fill = json.loads(fill_path.read_text(encoding="utf-8"))
readback = json.loads(readback_path.read_text(encoding="utf-8"))
written = {item["candidate_id"]: item for item in fill.get("written", [])}
actual = {item["candidate_id"]: item for item in readback.get("fields", [])}
for candidate_id, value in expected.items():
    if candidate_id not in written or str(written[candidate_id].get("readback_value")) != value:
        raise SystemExit(f"Fill readback mismatch for {candidate_id}.")
    if candidate_id not in actual or str(actual[candidate_id].get("value", "")) != value:
        raise SystemExit(f"Independent readback mismatch for {candidate_id}.")

report = {
    "operation": "roundtrip_local_pdf",
    "status": "complete",
    "template_sha256": digest,
    "candidate_count": len(expected),
    "source": source,
    "source_kind": {
        "local_pdf": "local_pdf",
        "direct_pdf": "direct_pdf_url",
        "landing_page": "cra_landing_page",
    }[source_kind],
    "selected_pdf_url": (
        json.loads(intake_path.read_text(encoding="utf-8")).get("pdf_url")
        or (source if source_kind == "direct_pdf" else None)
    ),
    "semantic_mapping_status": readback.get("semantic_mapping_status", "review_required"),
    "tax_validation_status": readback.get("tax_validation_status", "not_implemented"),
    "artifacts": {
        name: str(run_dir / name)
        for name in ("intake.sqlite", "intake.json", "description.json", "request.json",
                     "filled.pdf", "fill.json", "readback.json")
    },
}
(run_dir / "roundtrip.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, sort_keys=True))
PY
