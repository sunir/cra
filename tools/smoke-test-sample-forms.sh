#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required; install it, then rerun this script from any directory." >&2
  exit 127
fi

mkdir -p build/manual-test
run_dir="$(mktemp -d build/manual-test/sample-forms.XXXXXXXX)"

t1_pdf="data/sources/t1-national/5000-r-fill-25e.pdf"
t1_hash="7ae0da92bce93773648c3ff52da87e2d37b4aab467503cf9d99ef0034239c591"
t1_fr_pdf="data/sources/t1-national/5000-r-fill-25f.pdf"
t1_fr_hash="092d796526721bf29c30c8c0c9dd7f6a9c01d37f46878d6d59f5a2babf240992"
t2201_en_pdf="data/sources/t1-supporting/t2201/en/t2201-fill-23e.pdf"
t2201_en_hash="f3d998589724f57bc1f1d5d8127d004f04a24c332227a88ef5e027fa58e7a2c7"
t2201_fr_pdf="data/sources/t1-supporting/t2201/fr/t2201-fill-23f.pdf"
t2201_fr_hash="f98791c2d313fd4fbc36e9ae7d9ed2fe9633c2799bad752d29b451e72b0c96c8"
t2202_en_pdf="data/sources/t1-inputs/t2202/en/t2202-fill-25e.pdf"
t2202_en_hash="ae7e1e1dca315ace950b8fb8303e39ac05433e9bc2bec38e20dfd5984bc3efe2"
t2202_fr_pdf="data/sources/t1-inputs/t2202/fr/t2202-fill-25f.pdf"
t2202_fr_hash="5ce4afe5baaf43e3931528c1c84e34a0bbc2d3588439eca5342e0522bc273980"
t4_en_pdf="data/sources/t1-inputs/t4/en/t4-fill-26e.pdf"
t4_en_hash="7ec003a892deaa170467b468ada33384bc64a3ded677be05af2e7d6757c8a94c"
t4_fr_pdf="data/sources/t1-inputs/t4/fr/t4-fill-26f.pdf"
t4_fr_hash="42a2932877014af76f14ac59dd6af23eacfb49dc272f6d3c5ab455599e2d3b39"
s3_en_pdf="data/sources/t1-ontario/5000-s3-fill-25e.pdf"
t4a_en_pdf="data/sources/t1-inputs/t4a/en/t4a-fill-25e.pdf"
t4a_en_hash="7b534d9989ac9acd5f361d500876c3e5ddb70b26fd1d74cf9ba26465cd1e6628"
t4a_fr_pdf="data/sources/t1-inputs/t4a/fr/t4a-fill-25f.pdf"
t4a_fr_hash="c94c55cee5e14b0572258ca2e8242f829c682b0730075118d523c6d12da806a7"
t4fhsa_en_pdf="data/sources/t4fhsa/t4fhsa-fill-25e.pdf"
t4fhsa_en_hash="39e25e0200b280af71b424f21d0737052776efbe9b35f59c16a3a4b89a5ff8cb"
t4fhsa_fr_pdf="data/sources/t4fhsa/t4fhsa-fill-25f.pdf"
t4fhsa_fr_hash="6d0a6d95aa75570042b252ea52add68a746d47e48bedd157e042d8ed1442180b"
t4rsp_en_pdf="data/sources/t4rsp/t4rsp-fill-26e.pdf"
t4rsp_en_hash="023d28107019b5eb51ed3701402603859ae662bb167c18bb316e09f0e45d4195"
t4rsp_fr_pdf="data/sources/t4rsp/t4rsp-fill-26f.pdf"
t4rsp_fr_hash="25b536d221494804cbd5e5b7523094c0580aec0a6cecf754cd00b08a56de49ce"
t4rif_en_pdf="data/sources/t4rif/t4rif-fill-26e.pdf"
t4rif_en_hash="7c8b7844f955200477576b328f2356caba8b658d4a7fb04c874ac04d9adf27b7"
t4rif_fr_pdf="data/sources/t4rif/t4rif-fill-26f.pdf"
t4rif_fr_hash="e84424eb5932876a6585a6ca13ac1f2b4b7c62e98399f90d6710e57c5fd72166"
t4e_en_pdf="data/sources/t1-inputs/t4e/en/t4e-fill-26e.pdf"
t4e_en_hash="aaa102d8d3acc446047adf93372685b7c7104ab63084135033a57906a768b1f4"
t4e_fr_pdf="data/sources/t1-inputs/t4e/fr/t4e-fill-26f.pdf"
t4e_fr_hash="62de84a10bdddc94ae1f223831b9592b7c0143ea217f59cc0d23efde24b8a661"
t5008_en_pdf="data/sources/t1-inputs/t5008/en/t5008-fill-26e.pdf"
t5008_en_hash="15b443b916d10e980eddc5bc326231569e192dbe28f16f154ee7da4b4fb05036"
t5008_fr_pdf="data/sources/t1-inputs/t5008/fr/t5008-fill-26f.pdf"
t5008_fr_hash="d44be1ea5b1d28e1a0a8f046df3113df9e4d2950b3871364700d297088fe2125"
t5_en_pdf="data/sources/t5/t5-fill-25e.pdf"
t5_en_hash="ebf9daa8278e8954a2f4d499583a927f236dca28457798e9aaa76145ef8e75c0"
t5_fr_pdf="data/sources/t5/t5-fill-25f.pdf"
t5_fr_hash="1124cae11d3057a9b97d17f5115bf857a9695deb55f237fc722d9030d8dc9174"
t3_en_pdf="data/sources/t3/t3-fill-25e.pdf"
t3_en_hash="7b04cff6ca5d74949e994b8bf243376da24b2f4d67e9e62a736213c3295e97e1"
t3_fr_pdf="data/sources/t3/t3-fill-25f.pdf"
t3_fr_hash="dc201757d9764525e0b8e068212fa31b43b4616d80196ff88e432b322fea8067"
s3_en_hash="23f3a645303fdc8b070dfbbd9559f0992e37d73d02a7df6fbdc589b832082565"
s3_fr_pdf="data/sources/t1-ontario/5000-s3-fill-25f.pdf"
s3_fr_hash="147a6961f21676d60342dbad9172dc514cc07c4dd44535e66df69af836d73bf3"
t2_pdf="data/sources/t2/t2-fill-26e.pdf"
t2_fr_pdf="data/sources/t2/t2-fill-26f.pdf"
s49_en_pdf="data/sources/t2-indexed/T2SCH49/en/T2SCH49-CRA-t2sch49-fill-26.pdf"
s49_fr_pdf="data/sources/t2-indexed/T2SCH49/fr/T2SCH49-CRA-t2sch49-fill-26.pdf"
s524_en_pdf="data/sources/t2-indexed/T2SCH524/en/T2SCH524-CRA-t2sch524-fill-08.pdf"
s524_fr_pdf="data/sources/t2-indexed/T2SCH524/fr/T2SCH524-CRA-t2sch524-fill-08.pdf"
s524_en_hash="fc57f15cda8e65344649a9f2cf53664abe8abc1ec643114e7c91d1f267257c29"
s524_fr_hash="9edad5e28a86c4e337ccdcfb0ce78ea8758042ac487c128e50de0177fe766b0b"
s525_en_pdf="data/sources/t2-indexed/T2SCH525/en/T2SCH525-CRA-t2sch525-fill-17.pdf"
s525_fr_pdf="data/sources/t2-indexed/T2SCH525/fr/T2SCH525-CRA-t2sch525-fill-17.pdf"
s525_en_hash="36ea85459808002d1f113e44452f26bedea310f6ea942329263985b951b1639e"
s525_fr_hash="8b2d714e11e35a86b778267249fe5b40fa56d58a7a907e709e58ca77284ab8f1"
s101_en_pdf="data/sources/t2-indexed/T2SCH101/en/T2SCH101-CRA-t2sch101-fill-20.pdf"
s101_fr_pdf="data/sources/t2-indexed/T2SCH101/fr/T2SCH101-CRA-t2sch101-fill-20.pdf"
s11_en_pdf="data/sources/t2-indexed/T2SCH11/en/T2SCH11-CRA-t2sch11-fill-00.pdf"
s11_fr_pdf="data/sources/t2-indexed/T2SCH11/fr/T2SCH11-CRA-t2sch11-fill-00.pdf"
s14_en_pdf="data/sources/t2-indexed/T2SCH14/en/T2SCH14-CRA-t2sch14-fill-99.pdf"
s14_fr_pdf="data/sources/t2-indexed/T2SCH14/fr/T2SCH14-CRA-t2sch14-fill-99.pdf"
s9_en_pdf="data/sources/t2-indexed/T2SCH9/en/T2SCH9-CRA-t2sch9-fill-11.pdf"
s9_fr_pdf="data/sources/t2-indexed/T2SCH9/fr/T2SCH9-CRA-t2sch9-fill-11.pdf"
s44_en_pdf="data/sources/t2-indexed/T2SCH44/en/T2SCH44-CRA-t2sch44-fill-07.pdf"
s44_fr_pdf="data/sources/t2-indexed/T2SCH44/fr/T2SCH44-CRA-t2sch44-fill-07.pdf"
s29_en_pdf="data/sources/t2-indexed/T2SCH29/en/T2SCH29-CRA-t2sch29-fill-99.pdf"
s29_fr_pdf="data/sources/t2-indexed/T2SCH29/fr/T2SCH29-CRA-t2sch29-fill-99.pdf"
s19_en_pdf="data/sources/t2-indexed/T2SCH19/en/T2SCH19-CRA-t2sch19-fill-09.pdf"
s19_fr_pdf="data/sources/t2-indexed/T2SCH19/fr/T2SCH19-CRA-t2sch19-fill-09.pdf"
s22_en_pdf="data/sources/t2-indexed/T2SCH22/en/T2SCH22-CRA-t2sch22-fill-11.pdf"
s22_fr_pdf="data/sources/t2-indexed/T2SCH22/fr/T2SCH22-CRA-t2sch22-fill-11.pdf"
s302_en_pdf="data/sources/t2-indexed/T2SCH302/en/T2SCH302-CRA-t2sch302-fill-03.pdf"
s302_fr_pdf="data/sources/t2-indexed/T2SCH302/fr/T2SCH302-CRA-t2sch302-fill-03.pdf"
s303_en_pdf="data/sources/t2-indexed/T2SCH303/en/T2SCH303-CRA-t2sch303-fill-17.pdf"
s303_fr_pdf="data/sources/t2-indexed/T2SCH303/fr/T2SCH303-CRA-t2sch303-fill-17.pdf"
s306_en_pdf="data/sources/t2-indexed/T2SCH306/en/T2SCH306-CRA-t2sch306-fill-09.pdf"
s306_fr_pdf="data/sources/t2-indexed/T2SCH306/fr/T2SCH306-CRA-t2sch306-fill-09.pdf"
s340_en_pdf="data/sources/t2-indexed/T2SCH340/en/T2SCH340-CRA-t2sch340-fill-04.pdf"
s340_fr_pdf="data/sources/t2-indexed/T2SCH340/fr/T2SCH340-CRA-t2sch340-fill-04.pdf"
s341_en_pdf="data/sources/t2-indexed/T2SCH341/en/T2SCH341-CRA-t2sch341-fill-25.pdf"
s341_fr_pdf="data/sources/t2-indexed/T2SCH341/fr/T2SCH341-CRA-t2sch341-fill-25.pdf"
s346_en_pdf="data/sources/t2-indexed/T2SCH346/en/T2SCH346-CRA-t2sch346-fill-25.pdf"
s346_fr_pdf="data/sources/t2-indexed/T2SCH346/fr/T2SCH346-CRA-t2sch346-fill-25.pdf"
s347_en_pdf="data/sources/t2-indexed/T2SCH347/en/T2SCH347-CRA-t2sch347-fill-20.pdf"
s347_fr_pdf="data/sources/t2-indexed/T2SCH347/fr/T2SCH347-CRA-t2sch347-fill-20.pdf"
s348_en_pdf="data/sources/t2-indexed/T2SCH348/en/T2SCH348-CRA-t2sch348-fill-20.pdf"
s348_fr_pdf="data/sources/t2-indexed/T2SCH348/fr/T2SCH348-CRA-t2sch348-fill-20.pdf"
s349_en_pdf="data/sources/t2-indexed/T2SCH349/en/T2SCH349-CRA-t2sch349-fill-24.pdf"
s349_fr_pdf="data/sources/t2-indexed/T2SCH349/fr/T2SCH349-CRA-t2sch349-fill-24.pdf"
s350_en_pdf="data/sources/t2-indexed/T2SCH350/en/T2SCH350-CRA-t2sch350-fill-24.pdf"
s350_fr_pdf="data/sources/t2-indexed/T2SCH350/fr/T2SCH350-CRA-t2sch350-fill-24.pdf"
s351_en_pdf="data/sources/t2-indexed/T2SCH351/en/T2SCH351-CRA-t2sch351-fill-21.pdf"
s351_fr_pdf="data/sources/t2-indexed/T2SCH351/fr/T2SCH351-CRA-t2sch351-fill-21.pdf"
s352_en_pdf="data/sources/t2-indexed/T2SCH352/en/T2SCH352-CRA-t2sch352-fill-22.pdf"
s352_fr_pdf="data/sources/t2-indexed/T2SCH352/fr/T2SCH352-CRA-t2sch352-fill-22.pdf"
s353_en_pdf="data/sources/t2-indexed/T2SCH353/en/T2SCH353-CRA-t2sch353-fill-24.pdf"
s353_fr_pdf="data/sources/t2-indexed/T2SCH353/fr/T2SCH353-CRA-t2sch353-fill-24.pdf"
s360_en_pdf="data/sources/t2-indexed/T2SCH360/en/T2SCH360-CRA-t2sch360-fill-11.pdf"
s360_fr_pdf="data/sources/t2-indexed/T2SCH360/fr/T2SCH360-CRA-t2sch360-fill-11.pdf"
s366_en_pdf="data/sources/t2-indexed/T2SCH366/en/T2SCH366-CRA-t2sch366-fill-22.pdf"
s366_fr_pdf="data/sources/t2-indexed/T2SCH366/fr/T2SCH366-CRA-t2sch366-fill-22.pdf"
s367_en_pdf="data/sources/t2-indexed/T2SCH367/en/T2SCH367-CRA-t2sch367-fill-14.pdf"
s367_fr_pdf="data/sources/t2-indexed/T2SCH367/fr/T2SCH367-CRA-t2sch367-fill-14.pdf"
s380_en_pdf="data/sources/t2-indexed/T2SCH380/en/T2SCH380-CRA-t2sch380-fill-20.pdf"
s380_fr_pdf="data/sources/t2-indexed/T2SCH380/fr/T2SCH380-CRA-t2sch380-fill-20.pdf"
s384_en_pdf="data/sources/t2-indexed/T2SCH384/en/T2SCH384-CRA-t2sch384-fill-21.pdf"
s384_fr_pdf="data/sources/t2-indexed/T2SCH384/fr/T2SCH384-CRA-t2sch384-fill-21.pdf"
s383_en_pdf="data/sources/t2-indexed/T2SCH383/en/T2SCH383-CRA-t2sch383-fill-20.pdf"
s383_fr_pdf="data/sources/t2-indexed/T2SCH383/fr/T2SCH383-CRA-t2sch383-fill-20.pdf"
s13_en_pdf="data/sources/t2-indexed/T2SCH13/en/T2SCH13-CRA-t2sch13-fill-22.pdf"
s13_fr_pdf="data/sources/t2-indexed/T2SCH13/fr/T2SCH13-CRA-t2sch13-fill-22.pdf"
s15_en_pdf="data/sources/t2-indexed/T2SCH15/en/T2SCH15-CRA-t2sch15-fill-13.pdf"
s15_fr_pdf="data/sources/t2-indexed/T2SCH15/fr/T2SCH15-CRA-t2sch15-fill-13.pdf"
s17_en_pdf="data/sources/t2-indexed/T2SCH17/en/T2SCH17-CRA-t2sch17-fill-22.pdf"
s17_fr_pdf="data/sources/t2-indexed/T2SCH17/fr/T2SCH17-CRA-t2sch17-fill-22.pdf"
s6_en_pdf="data/sources/t2-indexed/T2SCH6/en/T2SCH6-CRA-t2sch6-fill-24.pdf"
s6_fr_pdf="data/sources/t2-indexed/T2SCH6/fr/T2SCH6-CRA-t2sch6-fill-24.pdf"
s385_en_pdf="data/sources/t2-indexed/T2SCH385/en/T2SCH385-CRA-t2sch385-fill-23.pdf"
s385_fr_pdf="data/sources/t2-indexed/T2SCH385/fr/T2SCH385-CRA-t2sch385-fill-23.pdf"
s430_en_pdf="data/sources/t2-indexed/T2SCH430/en/T2SCH430-CRA-t2sch430-fill-24.pdf"
s430_fr_pdf="data/sources/t2-indexed/T2SCH430/fr/T2SCH430-CRA-t2sch430-fill-24.pdf"
s432_en_pdf="data/sources/t2-indexed/T2SCH432/en/T2SCH432-CRA-t2sch432-fill-22.pdf"
s432_fr_pdf="data/sources/t2-indexed/T2SCH432/fr/T2SCH432-CRA-t2sch432-fill-22.pdf"
s16_en_pdf="data/sources/t2-indexed/T2SCH16/en/T2SCH16-CRA-t2sch16-fill-26.pdf"
s16_fr_pdf="data/sources/t2-indexed/T2SCH16/fr/T2SCH16-CRA-t2sch16-fill-26.pdf"
s301_en_pdf="data/sources/t2-indexed/T2SCH301/en/T2SCH301-CRA-t2sch301-fill-10.pdf"
s301_fr_pdf="data/sources/t2-indexed/T2SCH301/fr/T2SCH301-CRA-t2sch301-fill-10.pdf"
s502_en_pdf="data/sources/t2-indexed/T2SCH502/en/T2SCH502-CRA-t2sch502-fill-22.pdf"
s502_fr_pdf="data/sources/t2-indexed/T2SCH502/fr/T2SCH502-CRA-t2sch502-fill-22.pdf"
s444_en_pdf="data/sources/t2-indexed/T2SCH444/en/t2sch444-fill-25e.pdf"
s444_fr_pdf="data/sources/t2-indexed/T2SCH444/fr/t2sch444-fill-25f.pdf"
t5007_en_pdf="data/sources/t5007/t5007-fill-26e.pdf"
t5007_fr_pdf="data/sources/t5007/t5007-fill-26f.pdf"
t5007_en_hash="4770a912d7c6e4f759e0d387c78d16a68978fc3745f6d619329d103762f12cde"
t5007_fr_hash="8754807b477adc7e81e85743292084fe3280cc95308ee25d869ccdb0531ea5c1"

run_t1() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t1-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" \
    --form-id 5000-R --language "$language" > "$run_dir/t1-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$template_hash" \
    > "$run_dir/t1-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t1-$language-filled.pdf" \
    > "$run_dir/t1-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t1-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00001 --field xfa:00002 --field xfa:00007 --field xfa:00044 \
    --field xfa:00287 \
    > "$run_dir/t1-$language-readback.json"
}

run_t1 en "$t1_pdf" "$t1_hash" specs/examples/t1-5000-r-generic-fill.en.json
run_t1 fr "$t1_fr_pdf" "$t1_fr_hash" specs/examples/t1-5000-r-generic-fill.fr.json

run_t2201_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t2201-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2201 --language "$language" \
    > "$run_dir/t2201-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$template_hash" \
    > "$run_dir/t2201-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2201-$language-filled.pdf" \
    > "$run_dir/t2201-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2201-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00003 --field xfa:00004 --field xfa:00007 \
    > "$run_dir/t2201-$language-readback.json"
}

run_t2201_generic en "$t2201_en_pdf" "$t2201_en_hash" \
  specs/examples/t2201-generic-fill.en.json
run_t2201_generic fr "$t2201_fr_pdf" "$t2201_fr_hash" \
  specs/examples/t2201-generic-fill.fr.json

run_t4_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t4-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T4 --language "$language" \
    > "$run_dir/t4-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$template_hash" \
    > "$run_dir/t4-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t4-$language-filled.pdf" \
    > "$run_dir/t4-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t4-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00001 --field xfa:00003 --field xfa:00011 --field xfa:00012 \
    > "$run_dir/t4-$language-readback.json"
}

run_t4_generic en "$t4_en_pdf" "$t4_en_hash" specs/examples/t4-generic-fill.en.json
run_t4_generic fr "$t4_fr_pdf" "$t4_fr_hash" specs/examples/t4-generic-fill.fr.json

run_t4a_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t4a-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T4A --language "$language" \
    > "$run_dir/t4a-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$template_hash" \
    > "$run_dir/t4a-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t4a-$language-filled.pdf" \
    > "$run_dir/t4a-$language-fill.json"
  local -a field_args=(--field xfa:00001)
  if [[ "$language" == "en" ]]; then
    field_args+=(--field xfa:00004 --field xfa:00005)
  else
    field_args+=(--field xfa:00003 --field xfa:00004)
  fi
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t4a-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" "${field_args[@]}" \
    > "$run_dir/t4a-$language-readback.json"
}

run_t4a_generic en "$t4a_en_pdf" "$t4a_en_hash" specs/examples/t4a-generic-fill.en.json
run_t4a_generic fr "$t4a_fr_pdf" "$t4a_fr_hash" specs/examples/t4a-generic-fill.fr.json

run_t4fhsa_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t4fhsa-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T4FHSA --language "$language" \
    > "$run_dir/t4fhsa-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$template_hash" \
    > "$run_dir/t4fhsa-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t4fhsa-$language-filled.pdf" \
    > "$run_dir/t4fhsa-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t4fhsa-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00002 --field xfa:00003 --field xfa:00008 --field xfa:00016 \
    > "$run_dir/t4fhsa-$language-readback.json"
}

run_t4fhsa_generic en "$t4fhsa_en_pdf" "$t4fhsa_en_hash" specs/examples/t4fhsa-generic-fill.en.json
run_t4fhsa_generic fr "$t4fhsa_fr_pdf" "$t4fhsa_fr_hash" specs/examples/t4fhsa-generic-fill.fr.json

run_t4rsp_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t4rsp-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T4RSP --language "$language" \
    > "$run_dir/t4rsp-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$template_hash" \
    > "$run_dir/t4rsp-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t4rsp-$language-filled.pdf" \
    > "$run_dir/t4rsp-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t4rsp-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00006 --field xfa:00010 --field xfa:00024 \
    > "$run_dir/t4rsp-$language-readback.json"
}

run_t4rsp_generic en "$t4rsp_en_pdf" "$t4rsp_en_hash" specs/examples/t4rsp-generic-fill.en.json
run_t4rsp_generic fr "$t4rsp_fr_pdf" "$t4rsp_fr_hash" specs/examples/t4rsp-generic-fill.fr.json

run_t4rif_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t4rif-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T4RIF --language "$language" \
    > "$run_dir/t4rif-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$template_hash" \
    > "$run_dir/t4rif-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t4rif-$language-filled.pdf" \
    > "$run_dir/t4rif-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t4rif-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00003 --field xfa:00009 --field xfa:00020 \
    > "$run_dir/t4rif-$language-readback.json"
}

run_t4rif_generic en "$t4rif_en_pdf" "$t4rif_en_hash" specs/examples/t4rif-generic-fill.en.json
run_t4rif_generic fr "$t4rif_fr_pdf" "$t4rif_fr_hash" specs/examples/t4rif-generic-fill.fr.json

run_t4e_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t4e-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T4E --language "$language" \
    > "$run_dir/t4e-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$template_hash" \
    > "$run_dir/t4e-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t4e-$language-filled.pdf" \
    > "$run_dir/t4e-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t4e-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00003 --field xfa:00008 --field xfa:00024 \
    > "$run_dir/t4e-$language-readback.json"
}

run_t4e_generic en "$t4e_en_pdf" "$t4e_en_hash" specs/examples/t4e-generic-fill.en.json
run_t4e_generic fr "$t4e_fr_pdf" "$t4e_fr_hash" specs/examples/t4e-generic-fill.fr.json

run_t2202_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t2202-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2202 --language "$language" \
    > "$run_dir/t2202-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$template_hash" \
    > "$run_dir/t2202-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2202-$language-filled.pdf" \
    > "$run_dir/t2202-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2202-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00001 --field xfa:00002 --field xfa:00005 --field xfa:00006 \
    --field xfa:00007 --field xfa:00008 --field xfa:00009 \
    --field xfa:00012 --field xfa:00013 --field xfa:00014 \
    --field xfa:00015 --field xfa:00016 --field xfa:00017 \
    --field xfa:00036 --field xfa:00037 --field xfa:00040 --field xfa:00041 \
    --field xfa:00042 --field xfa:00043 --field xfa:00044 \
    --field xfa:00047 --field xfa:00048 --field xfa:00049 \
    --field xfa:00050 --field xfa:00051 --field xfa:00052 \
    > "$run_dir/t2202-$language-readback.json"
}

run_t2202_generic en "$t2202_en_pdf" "$t2202_en_hash" specs/examples/t2202-generic-fill.en.json
run_t2202_generic fr "$t2202_fr_pdf" "$t2202_fr_hash" specs/examples/t2202-generic-fill.fr.json

run_t5008_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t5008-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T5008 --language "$language" \
    > "$run_dir/t5008-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$template_hash" \
    > "$run_dir/t5008-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t5008-$language-filled.pdf" \
    > "$run_dir/t5008-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t5008-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00010 --field xfa:00012 --field xfa:00014 --field xfa:00015 \
    --field xfa:00029 --field xfa:00031 --field xfa:00033 --field xfa:00034 \
    --field xfa:00048 --field xfa:00050 --field xfa:00052 --field xfa:00053 \
    > "$run_dir/t5008-$language-readback.json"
}

run_t5008_generic en "$t5008_en_pdf" "$t5008_en_hash" specs/examples/t5008-generic-fill.en.json
run_t5008_generic fr "$t5008_fr_pdf" "$t5008_fr_hash" specs/examples/t5008-generic-fill.fr.json

run_t5_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t5-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T5 --language "$language" \
    > "$run_dir/t5-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$template_hash" \
    > "$run_dir/t5-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t5-$language-filled.pdf" \
    > "$run_dir/t5-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t5-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00007 --field xfa:00013 --field xfa:00022 \
    > "$run_dir/t5-$language-readback.json"
}

run_t5_generic en "$t5_en_pdf" "$t5_en_hash" specs/examples/t5-generic-fill.en.json
run_t5_generic fr "$t5_fr_pdf" "$t5_fr_hash" specs/examples/t5-generic-fill.fr.json

run_t3_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t3-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T3 --language "$language" \
    > "$run_dir/t3-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$template_hash" \
    > "$run_dir/t3-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t3-$language-filled.pdf" \
    > "$run_dir/t3-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t3-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00003 --field xfa:00004 --field xfa:00029 \
    > "$run_dir/t3-$language-readback.json"
}

run_t3_generic en "$t3_en_pdf" "$t3_en_hash" specs/examples/t3-generic-fill.en.json
run_t3_generic fr "$t3_fr_pdf" "$t3_fr_hash" specs/examples/t3-generic-fill.fr.json

run_t1_schedule3() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t1-s3-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" \
    --form-id 5000-S3 --language "$language" > "$run_dir/t1-s3-$language-intake.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t1-s3-$language-filled.pdf" \
    > "$run_dir/t1-s3-$language-fill.json"
  uv run --active python -m cra_forms read-intake-xfa \
    --pdf "$run_dir/t1-s3-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00005 --field xfa:00012 \
    --field xfa:00015 --field xfa:00018 --field xfa:00023 --field xfa:00062 \
    > "$run_dir/t1-s3-$language-readback.json"
}

run_t1_schedule3 en "$s3_en_pdf" "$s3_en_hash" \
  specs/examples/t1-5000-s3-generic-fill.en.json
run_t1_schedule3 fr "$s3_fr_pdf" "$s3_fr_hash" \
  specs/examples/t1-5000-s3-generic-fill.fr.json

run_t2() {
  local language="$1" pdf="$2" values="$3" manifest="$4"
  local database="$run_dir/t2-$language.sqlite"
  uv run --active python -m cra_forms ingest \
    --manifest "$manifest" \
    --pdf "$pdf" --database "$database" > "$run_dir/t2-$language-ingest.json"
  uv run --active python -m cra_forms fill \
    --template "$pdf" --values "$values" \
    --output "$run_dir/t2-$language-filled.pdf" --form T2 \
    --edition T2-2025-and-later-2026-05-04 --language "$language" \
    --database "$database" > "$run_dir/t2-$language-fill.json"
  uv run --active python -m cra_forms read \
    --pdf "$run_dir/t2-$language-filled.pdf" --database "$database" \
    --field T2:T2-2025-and-later-2026-05-04:line:011:0:text \
    > "$run_dir/t2-$language-readback.json"
}

run_t2 en "$t2_pdf" specs/examples/t2-fill-values.en.json data/sources/t2/t2-fill-26e.manifest.json
run_t2 fr "$t2_fr_pdf" specs/examples/t2-fill-values.fr.json data/sources/t2/t2-fill-26f.manifest.json

run_t2_schedule101_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s101-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH101 --language "$language" \
    > "$run_dir/t2-s101-$language-intake.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s101-$language-filled.pdf" \
    > "$run_dir/t2-s101-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s101-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00001 --field xfa:00002 --field xfa:00004 --field xfa:00005 \
    > "$run_dir/t2-s101-$language-readback.json"
}

run_t2_schedule101_generic en "$s101_en_pdf" specs/examples/t2sch101-generic-fill.en.json
run_t2_schedule101_generic fr "$s101_fr_pdf" specs/examples/t2sch101-generic-fill.fr.json

run_t2_schedule11_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s11-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH11 --language "$language" \
    > "$run_dir/t2-s11-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s11-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s11-$language-filled.pdf" \
    > "$run_dir/t2-s11-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s11-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00002 --field xfa:00003 --field xfa:00005 --field xfa:00006 \
    > "$run_dir/t2-s11-$language-readback.json"
}

run_t2_schedule11_generic en "$s11_en_pdf" specs/examples/t2sch11-generic-fill.en.json
run_t2_schedule11_generic fr "$s11_fr_pdf" specs/examples/t2sch11-generic-fill.fr.json

run_t2_schedule14_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s14-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH14 --language "$language" \
    > "$run_dir/t2-s14-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s14-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s14-$language-filled.pdf" \
    > "$run_dir/t2-s14-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s14-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00002 --field xfa:00003 --field xfa:00005 --field xfa:00089 --field xfa:00091 \
    > "$run_dir/t2-s14-$language-readback.json"
}

run_t2_schedule14_generic en "$s14_en_pdf" specs/examples/t2sch14-generic-fill.en.json
run_t2_schedule14_generic fr "$s14_fr_pdf" specs/examples/t2sch14-generic-fill.fr.json

run_t2_schedule9_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s9-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH9 --language "$language" \
    > "$run_dir/t2-s9-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s9-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s9-$language-filled.pdf" \
    > "$run_dir/t2-s9-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s9-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00002 --field xfa:00003 --field xfa:00005 --field xfa:00122 --field xfa:00130 \
    > "$run_dir/t2-s9-$language-readback.json"
}

run_t2_schedule9_generic en "$s9_en_pdf" specs/examples/t2sch9-generic-fill.en.json
run_t2_schedule9_generic fr "$s9_fr_pdf" specs/examples/t2sch9-generic-fill.fr.json

run_t2_schedule44_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s44-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH44 --language "$language" \
    > "$run_dir/t2-s44-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s44-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s44-$language-filled.pdf" \
    > "$run_dir/t2-s44-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s44-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00002 --field xfa:00003 --field xfa:00005 --field xfa:00006 \
    --field xfa:00007 --field xfa:00068 --field xfa:00069 --field xfa:00070 \
    > "$run_dir/t2-s44-$language-readback.json"
}

run_t2_schedule44_generic en "$s44_en_pdf" specs/examples/t2sch44-generic-fill.en.json
run_t2_schedule44_generic fr "$s44_fr_pdf" specs/examples/t2sch44-generic-fill.fr.json

run_t2_schedule29_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s29-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH29 --language "$language" \
    > "$run_dir/t2-s29-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s29-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s29-$language-filled.pdf" \
    > "$run_dir/t2-s29-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s29-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00002 --field xfa:00003 --field xfa:00007 --field xfa:00009 \
    --field xfa:00010 --field xfa:00055 --field xfa:00057 --field xfa:00058 \
    > "$run_dir/t2-s29-$language-readback.json"
}

run_t2_schedule29_generic en "$s29_en_pdf" specs/examples/t2sch29-generic-fill.en.json
run_t2_schedule29_generic fr "$s29_fr_pdf" specs/examples/t2sch29-generic-fill.fr.json

run_t2_schedule19_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s19-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH19 --language "$language" \
    > "$run_dir/t2-s19-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s19-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s19-$language-filled.pdf" \
    > "$run_dir/t2-s19-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s19-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00002 --field xfa:00003 --field xfa:00005 --field xfa:00006 \
    --field xfa:00047 --field xfa:00048 \
    > "$run_dir/t2-s19-$language-readback.json"
}

run_t2_schedule19_generic en "$s19_en_pdf" specs/examples/t2sch19-generic-fill.en.json
run_t2_schedule19_generic fr "$s19_fr_pdf" specs/examples/t2sch19-generic-fill.fr.json

run_t2_schedule22_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s22-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH22 --language "$language" \
    > "$run_dir/t2-s22-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s22-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s22-$language-filled.pdf" \
    > "$run_dir/t2-s22-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s22-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00002 --field xfa:00003 --field xfa:00005 --field xfa:00006 \
    --field xfa:00007 --field xfa:00047 --field xfa:00048 --field xfa:00049 \
    > "$run_dir/t2-s22-$language-readback.json"
}

run_t2_schedule22_generic en "$s22_en_pdf" specs/examples/t2sch22-generic-fill.en.json
run_t2_schedule22_generic fr "$s22_fr_pdf" specs/examples/t2sch22-generic-fill.fr.json

run_t2_schedule302_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s302-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH302 --language "$language" \
    > "$run_dir/t2-s302-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s302-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s302-$language-filled.pdf" \
    > "$run_dir/t2-s302-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s302-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00002 --field xfa:00005 --field xfa:00006 \
    --field xfa:00041 --field xfa:00042 \
    --field xfa:00003 --field xfa:00004 \
    > "$run_dir/t2-s302-$language-readback.json"
}

run_t2_schedule302_generic en "$s302_en_pdf" specs/examples/t2sch302-generic-fill.en.json
run_t2_schedule302_generic fr "$s302_fr_pdf" specs/examples/t2sch302-generic-fill.fr.json

run_t2_schedule303_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s303-$language.sqlite"
  local digest last_receipt_id last_amount_id
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  if [[ "$language" == "fr" ]]; then
    last_receipt_id="xfa:00011"
    last_amount_id="xfa:00012"
  else
    last_receipt_id="xfa:00013"
    last_amount_id="xfa:00014"
  fi
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH303 --language "$language" \
    > "$run_dir/t2-s303-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s303-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s303-$language-filled.pdf" \
    > "$run_dir/t2-s303-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s303-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00002 --field xfa:00003 --field xfa:00005 --field xfa:00006 \
    --field "$last_receipt_id" --field "$last_amount_id" \
    > "$run_dir/t2-s303-$language-readback.json"
}

run_t2_schedule303_generic en "$s303_en_pdf" specs/examples/t2sch303-generic-fill.en.json
run_t2_schedule303_generic fr "$s303_fr_pdf" specs/examples/t2sch303-generic-fill.fr.json

run_t2_schedule306_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s306-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH306 --language "$language" \
    > "$run_dir/t2-s306-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s306-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s306-$language-filled.pdf" \
    > "$run_dir/t2-s306-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s306-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00002 --field xfa:00003 --field xfa:00004 \
    --field xfa:00035 --field xfa:00036 --field xfa:00037 \
    > "$run_dir/t2-s306-$language-readback.json"
}

run_t2_schedule306_generic en "$s306_en_pdf" specs/examples/t2sch306-generic-fill.en.json
run_t2_schedule306_generic fr "$s306_fr_pdf" specs/examples/t2sch306-generic-fill.fr.json

run_t2_schedule430_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s430-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH430 --language "$language" \
    > "$run_dir/t2-s430-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s430-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s430-$language-filled.pdf" \
    > "$run_dir/t2-s430-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s430-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00006 --field xfa:00007 --field xfa:00008 --field xfa:00009 --field xfa:00010 \
    --field xfa:00021 --field xfa:00022 --field xfa:00023 --field xfa:00024 --field xfa:00025 \
    --field xfa:00125 --field xfa:00126 --field xfa:00127 --field xfa:00128 --field xfa:00129 \
    --field xfa:00140 --field xfa:00141 --field xfa:00142 --field xfa:00143 --field xfa:00144 \
    > "$run_dir/t2-s430-$language-readback.json"
}

run_t2_schedule430_generic en "$s430_en_pdf" specs/examples/t2sch430-generic-fill.en.json
run_t2_schedule430_generic fr "$s430_fr_pdf" specs/examples/t2sch430-generic-fill.fr.json

run_t2_schedule340_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s340-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH340 --language "$language" \
    > "$run_dir/t2-s340-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s340-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s340-$language-filled.pdf" \
    > "$run_dir/t2-s340-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s340-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00014 --field xfa:00015 --field xfa:00016 \
    --field xfa:00026 --field xfa:00027 --field xfa:00028 \
    --field xfa:00045 --field xfa:00046 --field xfa:00047 \
    --field xfa:00057 --field xfa:00058 --field xfa:00059 \
    > "$run_dir/t2-s340-$language-readback.json"
}

run_t2_schedule340_generic en "$s340_en_pdf" specs/examples/t2sch340-generic-fill.en.json
run_t2_schedule340_generic fr "$s340_fr_pdf" specs/examples/t2sch340-generic-fill.fr.json

run_t2_schedule341_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s341-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH341 --language "$language" \
    > "$run_dir/t2-s341-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s341-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s341-$language-filled.pdf" \
    > "$run_dir/t2-s341-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s341-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00001 --field xfa:00002 --field xfa:00004 --field xfa:00006 \
    > "$run_dir/t2-s341-$language-readback.json"
}

run_t2_schedule341_generic en "$s341_en_pdf" specs/examples/t2sch341-generic-fill.en.json
run_t2_schedule341_generic fr "$s341_fr_pdf" specs/examples/t2sch341-generic-fill.fr.json

run_t2_schedule346_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s346-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH346 --language "$language" \
    > "$run_dir/t2-s346-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s346-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s346-$language-filled.pdf" \
    > "$run_dir/t2-s346-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s346-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00001 --field xfa:00002 \
    --field xfa:00042 --field xfa:00043 --field xfa:00044 --field xfa:00045 \
    --field xfa:00050 --field xfa:00051 --field xfa:00052 --field xfa:00053 \
    --field xfa:00054 --field xfa:00055 \
    > "$run_dir/t2-s346-$language-readback.json"
}

run_t2_schedule346_generic en "$s346_en_pdf" specs/examples/t2sch346-generic-fill.en.json
run_t2_schedule346_generic fr "$s346_fr_pdf" specs/examples/t2sch346-generic-fill.fr.json

run_t2_schedule347_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s347-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH347 --language "$language" \
    > "$run_dir/t2-s347-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s347-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s347-$language-filled.pdf" \
    > "$run_dir/t2-s347-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s347-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00001 --field xfa:00002 --field xfa:00004 --field xfa:00005 \
    --field xfa:00018 --field xfa:00019 --field xfa:00052 --field xfa:00053 \
    --field xfa:00054 \
    > "$run_dir/t2-s347-$language-readback.json"
}

run_t2_schedule347_generic en "$s347_en_pdf" specs/examples/t2sch347-generic-fill.en.json
run_t2_schedule347_generic fr "$s347_fr_pdf" specs/examples/t2sch347-generic-fill.fr.json

run_t2_schedule348_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s348-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH348 --language "$language" \
    > "$run_dir/t2-s348-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s348-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s348-$language-filled.pdf" \
    > "$run_dir/t2-s348-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s348-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00001 --field xfa:00002 --field xfa:00004 --field xfa:00005 \
    --field xfa:00040 --field xfa:00041 --field xfa:00042 \
    > "$run_dir/t2-s348-$language-readback.json"
}

run_t2_schedule348_generic en "$s348_en_pdf" specs/examples/t2sch348-generic-fill.en.json
run_t2_schedule348_generic fr "$s348_fr_pdf" specs/examples/t2sch348-generic-fill.fr.json

run_t2_schedule349_350_generic() {
  local form_id="$1" language="$2" pdf="$3" request="$4"
  local schedule_number="${form_id#T2SCH}"
  local prefix="t2-s${schedule_number}-${language}"
  local database="$run_dir/${prefix}.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id "$form_id" --language "$language" \
    > "$run_dir/${prefix}-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/${prefix}-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/${prefix}-filled.pdf" \
    > "$run_dir/${prefix}-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/${prefix}-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00001 --field xfa:00002 --field xfa:00003 --field xfa:00004 \
    --field xfa:00005 --field xfa:00012 --field xfa:00013 --field xfa:00014 \
    --field xfa:00015 --field xfa:00022 --field xfa:00023 \
    --field xfa:00027 --field xfa:00028 --field xfa:00029 --field xfa:00030 \
    --field xfa:00031 --field xfa:00032 --field xfa:00033 \
    --field xfa:00048 --field xfa:00049 --field xfa:00050 \
    > "$run_dir/${prefix}-readback.json"
}

run_t2_schedule349_350_generic T2SCH349 en "$s349_en_pdf" specs/examples/t2sch349-generic-fill.en.json
run_t2_schedule349_350_generic T2SCH349 fr "$s349_fr_pdf" specs/examples/t2sch349-generic-fill.fr.json
run_t2_schedule349_350_generic T2SCH350 en "$s350_en_pdf" specs/examples/t2sch350-generic-fill.en.json
run_t2_schedule349_350_generic T2SCH350 fr "$s350_fr_pdf" specs/examples/t2sch350-generic-fill.fr.json

run_t2_schedule351_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s351-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH351 --language "$language" \
    > "$run_dir/t2-s351-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s351-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s351-$language-filled.pdf" \
    > "$run_dir/t2-s351-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s351-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00001 --field xfa:00002 --field xfa:00004 --field xfa:00005 \
    --field xfa:00040 --field xfa:00041 --field xfa:00042 \
    > "$run_dir/t2-s351-$language-readback.json"
}

run_t2_schedule351_generic en "$s351_en_pdf" specs/examples/t2sch351-generic-fill.en.json
run_t2_schedule351_generic fr "$s351_fr_pdf" specs/examples/t2sch351-generic-fill.fr.json

run_t2_schedule352_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s352-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH352 --language "$language" \
    > "$run_dir/t2-s352-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s352-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s352-$language-filled.pdf" \
    > "$run_dir/t2-s352-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s352-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00001 --field xfa:00002 --field xfa:00004 --field xfa:00006 \
    --field xfa:00007 --field xfa:00026 --field xfa:00028 --field xfa:00032 \
    > "$run_dir/t2-s352-$language-readback.json"
}

run_t2_schedule352_generic en "$s352_en_pdf" specs/examples/t2sch352-generic-fill.en.json
run_t2_schedule352_generic fr "$s352_fr_pdf" specs/examples/t2sch352-generic-fill.fr.json

run_t2_schedule353_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s353-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH353 --language "$language" \
    > "$run_dir/t2-s353-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s353-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s353-$language-filled.pdf" \
    > "$run_dir/t2-s353-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s353-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00001 --field xfa:00002 --field xfa:00003 --field xfa:00034 \
    --field xfa:00035 --field xfa:00036 --field xfa:00037 \
    > "$run_dir/t2-s353-$language-readback.json"
}

run_t2_schedule353_generic en "$s353_en_pdf" specs/examples/t2sch353-generic-fill.en.json
run_t2_schedule353_generic fr "$s353_fr_pdf" specs/examples/t2sch353-generic-fill.fr.json

run_t2_schedule360_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s360-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  if [[ "$language" == "en" ]]; then
    local -a selected_fields=(xfa:00002 xfa:00003 xfa:00004 xfa:00005 xfa:00010 xfa:00011
      xfa:00012 xfa:00013 xfa:00014 xfa:00024 xfa:00025 xfa:00026 xfa:00057 xfa:00058 xfa:00063)
  else
    local -a selected_fields=(xfa:00002 xfa:00003 xfa:00004 xfa:00005 xfa:00006 xfa:00011
      xfa:00012 xfa:00013 xfa:00014 xfa:00024 xfa:00025 xfa:00026 xfa:00057 xfa:00058 xfa:00063)
  fi
  local -a field_args=()
  local field
  for field in "${selected_fields[@]}"; do
    field_args+=(--field "$field")
  done
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH360 --language "$language" \
    > "$run_dir/t2-s360-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s360-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s360-$language-filled.pdf" \
    > "$run_dir/t2-s360-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s360-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" "${field_args[@]}" \
    > "$run_dir/t2-s360-$language-readback.json"
}

run_t2_schedule360_generic en "$s360_en_pdf" specs/examples/t2sch360-generic-fill.en.json
run_t2_schedule360_generic fr "$s360_fr_pdf" specs/examples/t2sch360-generic-fill.fr.json

run_t2_schedule366_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s366-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  local -a selected_fields=(xfa:00001 xfa:00002 xfa:00003 xfa:00005 xfa:00006 xfa:00007
    xfa:00008 xfa:00009 xfa:00010 xfa:00011 xfa:00012 xfa:00013 xfa:00014 xfa:00015
    xfa:00016 xfa:00017 xfa:00018 xfa:00020 xfa:00021 xfa:00023 xfa:00025 xfa:00026
    xfa:00027 xfa:00029 xfa:00031 xfa:00033)
  local -a field_args=()
  local field
  for field in "${selected_fields[@]}"; do
    field_args+=(--field "$field")
  done
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH366 --language "$language" \
    > "$run_dir/t2-s366-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s366-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s366-$language-filled.pdf" \
    > "$run_dir/t2-s366-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s366-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" "${field_args[@]}" \
    > "$run_dir/t2-s366-$language-readback.json"
}

run_t2_schedule366_generic en "$s366_en_pdf" specs/examples/t2sch366-generic-fill.en.json
run_t2_schedule366_generic fr "$s366_fr_pdf" specs/examples/t2sch366-generic-fill.fr.json

run_t2_schedule367_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s367-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  local -a selected_fields=(xfa:00002 xfa:00003 xfa:00004 xfa:00005 xfa:00008 xfa:00010
    xfa:00011 xfa:00012 xfa:00013 xfa:00015 xfa:00016 xfa:00017 xfa:00020 xfa:00021
    xfa:00022 xfa:00023 xfa:00024 xfa:00037 xfa:00038 xfa:00039)
  local -a field_args=()
  local field
  for field in "${selected_fields[@]}"; do
    field_args+=(--field "$field")
  done
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH367 --language "$language" \
    > "$run_dir/t2-s367-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s367-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s367-$language-filled.pdf" \
    > "$run_dir/t2-s367-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s367-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" "${field_args[@]}" \
    > "$run_dir/t2-s367-$language-readback.json"
}

run_t2_schedule367_generic en "$s367_en_pdf" specs/examples/t2sch367-generic-fill.en.json
run_t2_schedule367_generic fr "$s367_fr_pdf" specs/examples/t2sch367-generic-fill.fr.json

run_t2_schedule380_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s380-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  local -a selected_fields=(xfa:00001 xfa:00002 xfa:00003 xfa:00004 xfa:00005 xfa:00006
    xfa:00007 xfa:00011 xfa:00013 xfa:00014 xfa:00028 xfa:00029 xfa:00031 xfa:00032
    xfa:00034 xfa:00037 xfa:00040 xfa:00041 xfa:00044 xfa:00045 xfa:00046 xfa:00047
    xfa:00048 xfa:00085 xfa:00086 xfa:00087 xfa:00089 xfa:00091 xfa:00096 xfa:00103)
  local -a field_args=()
  local field
  for field in "${selected_fields[@]}"; do
    field_args+=(--field "$field")
  done
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH380 --language "$language" \
    > "$run_dir/t2-s380-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s380-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s380-$language-filled.pdf" \
    > "$run_dir/t2-s380-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s380-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" "${field_args[@]}" \
    > "$run_dir/t2-s380-$language-readback.json"
}

run_t2_schedule380_generic en "$s380_en_pdf" specs/examples/t2sch380-generic-fill.en.json
run_t2_schedule380_generic fr "$s380_fr_pdf" specs/examples/t2sch380-generic-fill.fr.json

run_t2_schedule384_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s384-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  local -a selected_fields=(xfa:00002 xfa:00003 xfa:00004 xfa:00007 xfa:00008 xfa:00010
    xfa:00023 xfa:00024 xfa:00026 xfa:00028 xfa:00033 xfa:00034 xfa:00036 xfa:00049
    xfa:00050 xfa:00052 xfa:00054 xfa:00083 xfa:00084 xfa:00086 xfa:00105 xfa:00151
    xfa:00152 xfa:00154 xfa:00157 xfa:00176 xfa:00177 xfa:00179 xfa:00182 xfa:00190)
  local -a field_args=()
  local field
  for field in "${selected_fields[@]}"; do
    field_args+=(--field "$field")
  done
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH384 --language "$language" \
    > "$run_dir/t2-s384-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s384-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s384-$language-filled.pdf" \
    > "$run_dir/t2-s384-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s384-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" "${field_args[@]}" \
    > "$run_dir/t2-s384-$language-readback.json"
}

run_t2_schedule384_generic en "$s384_en_pdf" specs/examples/t2sch384-generic-fill.en.json
run_t2_schedule384_generic fr "$s384_fr_pdf" specs/examples/t2sch384-generic-fill.fr.json

run_t2_schedule383_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s383-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  local -a selected_fields=(xfa:00001 xfa:00002 xfa:00003 xfa:00005 xfa:00006 xfa:00007
    xfa:00008 xfa:00009 xfa:00010 xfa:00012 xfa:00014 xfa:00015 xfa:00016 xfa:00017
    xfa:00018 xfa:00019 xfa:00021)
  local -a field_args=()
  local field
  for field in "${selected_fields[@]}"; do
    field_args+=(--field "$field")
  done
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH383 --language "$language" \
    > "$run_dir/t2-s383-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s383-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s383-$language-filled.pdf" \
    > "$run_dir/t2-s383-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s383-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" "${field_args[@]}" \
    > "$run_dir/t2-s383-$language-readback.json"
}

run_t2_schedule383_generic en "$s383_en_pdf" specs/examples/t2sch383-generic-fill.en.json
run_t2_schedule383_generic fr "$s383_fr_pdf" specs/examples/t2sch383-generic-fill.fr.json

run_t2_schedule13_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s13-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  local -a selected_fields=(xfa:00001 xfa:00002 xfa:00003 xfa:00004 xfa:00005 xfa:00007
    xfa:00024 xfa:00025 xfa:00027 xfa:00028 xfa:00030 xfa:00031 xfa:00033)
  local -a field_args=()
  local field
  for field in "${selected_fields[@]}"; do field_args+=(--field "$field"); done
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH13 --language "$language" \
    > "$run_dir/t2-s13-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s13-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s13-$language-filled.pdf" \
    > "$run_dir/t2-s13-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s13-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" "${field_args[@]}" \
    > "$run_dir/t2-s13-$language-readback.json"
}

run_t2_schedule13_generic en "$s13_en_pdf" specs/examples/t2sch13-generic-fill.en.json
run_t2_schedule13_generic fr "$s13_fr_pdf" specs/examples/t2sch13-generic-fill.fr.json

run_t2_schedule15_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s15-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  local -a selected_fields=(xfa:00002 xfa:00003 xfa:00008 xfa:00009 xfa:00010 xfa:00011
    xfa:00068 xfa:00069 xfa:00070 xfa:00071 xfa:00073 xfa:00074 xfa:00075)
  local -a field_args=()
  local field
  for field in "${selected_fields[@]}"; do field_args+=(--field "$field"); done
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH15 --language "$language" \
    > "$run_dir/t2-s15-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s15-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s15-$language-filled.pdf" \
    > "$run_dir/t2-s15-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s15-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" "${field_args[@]}" \
    > "$run_dir/t2-s15-$language-readback.json"
}

run_t2_schedule15_generic en "$s15_en_pdf" specs/examples/t2sch15-generic-fill.en.json
run_t2_schedule15_generic fr "$s15_fr_pdf" specs/examples/t2sch15-generic-fill.fr.json

run_t2_schedule17_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s17-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  local -a selected_fields=(xfa:00001 xfa:00002 xfa:00004 xfa:00005 xfa:00006
    xfa:00016 xfa:00017 xfa:00018 xfa:00019 xfa:00020 xfa:00021
    xfa:00039 xfa:00044 xfa:00048 xfa:00060 xfa:00063 xfa:00065
    xfa:00082 xfa:00088)
  local -a field_args=()
  local field
  for field in "${selected_fields[@]}"; do field_args+=(--field "$field"); done
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH17 --language "$language" \
    > "$run_dir/t2-s17-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s17-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s17-$language-filled.pdf" \
    > "$run_dir/t2-s17-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s17-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" "${field_args[@]}" \
    > "$run_dir/t2-s17-$language-readback.json"
}

run_t2_schedule17_generic en "$s17_en_pdf" specs/examples/t2sch17-generic-fill.en.json
run_t2_schedule17_generic fr "$s17_fr_pdf" specs/examples/t2sch17-generic-fill.fr.json

run_t2_schedule6_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s6-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  local -a selected_fields=(xfa:00001 xfa:00002 xfa:00003 xfa:00007 xfa:00008 xfa:00009
    xfa:00010 xfa:00011 xfa:00012 xfa:00013 xfa:00014 xfa:00309 xfa:00310 xfa:00311)
  local -a field_args=()
  local field
  for field in "${selected_fields[@]}"; do field_args+=(--field "$field"); done
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH6 --language "$language" \
    > "$run_dir/t2-s6-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s6-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s6-$language-filled.pdf" \
    > "$run_dir/t2-s6-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s6-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" "${field_args[@]}" \
    > "$run_dir/t2-s6-$language-readback.json"
}

run_t2_schedule6_generic en "$s6_en_pdf" specs/examples/t2sch6-generic-fill.en.json
run_t2_schedule6_generic fr "$s6_fr_pdf" specs/examples/t2sch6-generic-fill.fr.json

run_t2_schedule385_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s385-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  local -a selected_fields=(xfa:00001 xfa:00002 xfa:00003 xfa:00004 xfa:00005 xfa:00006
    xfa:00007 xfa:00008 xfa:00009 xfa:00011 xfa:00012 xfa:00013 xfa:00014 xfa:00033
    xfa:00034 xfa:00035)
  local -a field_args=()
  local field
  for field in "${selected_fields[@]}"; do
    field_args+=(--field "$field")
  done
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH385 --language "$language" \
    > "$run_dir/t2-s385-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s385-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s385-$language-filled.pdf" \
    > "$run_dir/t2-s385-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s385-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" "${field_args[@]}" \
    > "$run_dir/t2-s385-$language-readback.json"
}

run_t2_schedule385_generic en "$s385_en_pdf" specs/examples/t2sch385-generic-fill.en.json
run_t2_schedule385_generic fr "$s385_fr_pdf" specs/examples/t2sch385-generic-fill.fr.json

run_t2_schedule49_generic() {
  local language="$1" pdf="$2" request="$3" template_hash="$4"
  local database="$run_dir/t2-s49-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" \
    --form-id T2SCH49 --language "$language" > "$run_dir/t2-s49-$language-intake.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s49-$language-filled.pdf" \
    > "$run_dir/t2-s49-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s49-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00007 --field xfa:00011 --field xfa:00010 \
    > "$run_dir/t2-s49-$language-readback.json"
}

run_t2_schedule49_generic en "$s49_en_pdf" \
  specs/examples/t2sch49-generic-fill.en.json \
  4530c89ed8024964e5d9d7b12926399a0dd56e58ad597d9046998ec54182639a
run_t2_schedule49_generic fr "$s49_fr_pdf" \
  specs/examples/t2sch49-generic-fill.fr.json \
  2ba6df09c1d5683853eb1e93874806028cb08a809dc5912fc053b5be601c5be3

run_t2_schedule524_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t2-s524-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" \
    --form-id T2SCH524 --language "$language" > "$run_dir/t2-s524-$language-intake.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s524-$language-filled.pdf" \
    > "$run_dir/t2-s524-$language-fill.json"
  local checkbox_fields=()
  for index in $(seq -w 5 25); do
    checkbox_fields+=(--field "$(printf 'xfa:%05d' "$((10#$index))")")
  done
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s524-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00002 --field xfa:00003 "${checkbox_fields[@]}" \
    > "$run_dir/t2-s524-$language-readback.json"
}

run_t2_schedule524_generic en "$s524_en_pdf" "$s524_en_hash" \
  specs/examples/t2sch524-generic-fill.en.json
run_t2_schedule524_generic fr "$s524_fr_pdf" "$s524_fr_hash" \
  specs/examples/t2sch524-generic-fill.fr.json

run_t2_schedule525_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t2-s525-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" \
    --form-id T2SCH525 --language "$language" > "$run_dir/t2-s525-$language-intake.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s525-$language-filled.pdf" \
    > "$run_dir/t2-s525-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s525-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" \
    --field xfa:00002 --field xfa:00003 --field xfa:00005 \
    > "$run_dir/t2-s525-$language-readback.json"
}

run_t2_schedule525_generic en "$s525_en_pdf" "$s525_en_hash" \
  specs/examples/t2sch525-generic-fill.en.json
run_t2_schedule525_generic fr "$s525_fr_pdf" "$s525_fr_hash" \
  specs/examples/t2sch525-generic-fill.fr.json

run_t2_schedule49_reviewed() {
  local language="$1" pdf="$2" manifest="$3"
  local database="$run_dir/t2-s49-reviewed-$language.sqlite"
  uv run --active python -m cra_forms ingest \
    --manifest "$manifest" --pdf "$pdf" --database "$database" \
    > "$run_dir/t2-s49-reviewed-$language-ingest.json"
  uv run --active python -m cra_forms fill \
    --template "$pdf" --values specs/examples/t2sch49-line495-values.json \
    --output "$run_dir/t2-s49-reviewed-$language-filled.pdf" \
    --form T2SCH49 --edition T2SCH49-CRA-t2sch49-fill-26 \
    --language "$language" --database "$database" \
    > "$run_dir/t2-s49-reviewed-$language-fill.json"
  uv run --active python -m cra_forms read \
    --pdf "$run_dir/t2-s49-reviewed-$language-filled.pdf" --database "$database" \
    --field T2SCH49:T2SCH49-CRA-t2sch49-fill-26:line:495:0:decimal \
    --field T2SCH49:T2SCH49-CRA-t2sch49-fill-26:line:075:0:enum \
    > "$run_dir/t2-s49-reviewed-$language-readback.json"
}

run_t2_schedule49_reviewed en "$s49_en_pdf" \
  data/sources/t2-indexed/T2SCH49/en/T2SCH49-CRA-t2sch49-fill-26.manifest.json
run_t2_schedule49_reviewed fr "$s49_fr_pdf" \
  data/sources/t2-indexed/T2SCH49/fr/T2SCH49-CRA-t2sch49-fill-26.manifest.json

run_t2_schedule432() {
  local language="$1" pdf="$2" values="$3" manifest="$4"
  local database="$run_dir/t2-s432-$language.sqlite"
  uv run --active python -m cra_forms ingest \
    --manifest "$manifest" --pdf "$pdf" --database "$database" \
    > "$run_dir/t2-s432-$language-ingest.json"
  uv run --active python -m cra_forms fill \
    --template "$pdf" --values "$values" \
    --output "$run_dir/t2-s432-$language-filled.pdf" \
    --form T2SCH432 --edition T2SCH432-CRA-t2sch432-fill-22 \
    --language "$language" --database "$database" \
    > "$run_dir/t2-s432-$language-fill.json"
  uv run --active python -m cra_forms read \
    --pdf "$run_dir/t2-s432-$language-filled.pdf" --database "$database" \
    --form T2SCH432 --edition T2SCH432-CRA-t2sch432-fill-22 \
    --language "$language" \
    --field T2SCH432:T2SCH432-CRA-t2sch432-fill-22:field_key:business_number:0:identifier \
    --field T2SCH432:T2SCH432-CRA-t2sch432-fill-22:field_key:corporation_name:0:text \
    --field T2SCH432:T2SCH432-CRA-t2sch432-fill-22:field_key:tax_year_end:0:date \
    --field T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:100:0:text \
    --field T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:200:0:decimal \
    --field T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:100:18:text \
    --field T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:200:18:decimal \
    --field T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:300:0:decimal \
    > "$run_dir/t2-s432-$language-readback.json"
}

run_t2_schedule432 en "$s432_en_pdf" \
  specs/examples/t2sch432-fill-values.en.json \
  data/sources/t2-indexed/T2SCH432/en/T2SCH432-CRA-t2sch432-fill-22.manifest.json
run_t2_schedule432 fr "$s432_fr_pdf" \
  specs/examples/t2sch432-fill-values.fr.json \
  data/sources/t2-indexed/T2SCH432/fr/T2SCH432-CRA-t2sch432-fill-22.manifest.json

run_t2_schedule16() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s16-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH16 --language "$language" \
    > "$run_dir/t2-s16-$language-intake.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s16-$language-filled.pdf" \
    > "$run_dir/t2-s16-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s16-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00001 --field xfa:00002 --field xfa:00004 \
    > "$run_dir/t2-s16-$language-readback.json"
}

run_t2_schedule16 en "$s16_en_pdf" specs/examples/t2sch16-generic-fill.en.json
run_t2_schedule16 fr "$s16_fr_pdf" specs/examples/t2sch16-generic-fill.fr.json

run_t2_schedule301_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s301-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH301 --language "$language" \
    > "$run_dir/t2-s301-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s301-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s301-$language-filled.pdf" \
    > "$run_dir/t2-s301-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s301-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    --field xfa:00002 --field xfa:00003 --field xfa:00005 \
    > "$run_dir/t2-s301-$language-readback.json"
}

run_t2_schedule301_generic en "$s301_en_pdf" specs/examples/t2sch301-generic-fill.en.json
run_t2_schedule301_generic fr "$s301_fr_pdf" specs/examples/t2sch301-generic-fill.fr.json

run_t2_schedule444_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s444-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH444 --language "$language" \
    > "$run_dir/t2-s444-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s444-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s444-$language-filled.pdf" \
    > "$run_dir/t2-s444-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s444-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" --field xfa:00001 --field xfa:00002 \
    > "$run_dir/t2-s444-$language-readback.json"
}

run_t2_schedule444_generic en "$s444_en_pdf" specs/examples/t2sch444-generic-fill.en.json
run_t2_schedule444_generic fr "$s444_fr_pdf" specs/examples/t2sch444-generic-fill.fr.json

run_t2_schedule502_generic() {
  local language="$1" pdf="$2" request="$3"
  local database="$run_dir/t2-s502-$language.sqlite"
  local digest
  digest="$(sha256sum "$pdf" | cut -d ' ' -f 1)"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" --form-id T2SCH502 --language "$language" \
    > "$run_dir/t2-s502-$language-intake.json"
  uv run --active python -m cra_forms describe-intake \
    --database "$database" --sha256 "$digest" \
    > "$run_dir/t2-s502-$language-description.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t2-s502-$language-filled.pdf" \
    > "$run_dir/t2-s502-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t2-s502-$language-filled.pdf" --database "$database" \
    --template-sha256 "$digest" \
    > "$run_dir/t2-s502-$language-readback.json"
}

run_t2_schedule502_generic en "$s502_en_pdf" specs/examples/t2sch502-generic-fill.en.json
run_t2_schedule502_generic fr "$s502_fr_pdf" specs/examples/t2sch502-generic-fill.fr.json

run_t5007_generic() {
  local language="$1" pdf="$2" template_hash="$3" request="$4"
  local database="$run_dir/t5007-$language.sqlite"
  uv run --active python -m cra_forms intake-pdf \
    --pdf "$pdf" --database "$database" \
    --form-id T5007 --language "$language" > "$run_dir/t5007-$language-intake.json"
  uv run --active python -m cra_forms fill-intake \
    --pdf "$pdf" --database "$database" --request "$request" \
    --output "$run_dir/t5007-$language-filled.pdf" \
    > "$run_dir/t5007-$language-fill.json"
  uv run --active python -m cra_forms read-intake \
    --pdf "$run_dir/t5007-$language-filled.pdf" --database "$database" \
    --template-sha256 "$template_hash" --field xfa:00004 --field xfa:00005 \
    > "$run_dir/t5007-$language-readback.json"
}

run_t5007_generic en "$t5007_en_pdf" "$t5007_en_hash" specs/examples/t5007-generic-fill.en.json
run_t5007_generic fr "$t5007_fr_pdf" "$t5007_fr_hash" specs/examples/t5007-generic-fill.fr.json

run_t5007_reviewed() {
  local language="$1" pdf="$2" manifest="$3" values="$4"
  local database="$run_dir/t5007-reviewed-$language.sqlite"
  uv run --active python -m cra_forms ingest \
    --manifest "$manifest" --pdf "$pdf" --database "$database" \
    > "$run_dir/t5007-reviewed-$language-ingest.json"
  uv run --active python -m cra_forms fill \
    --template "$pdf" --values "$values" \
    --output "$run_dir/t5007-reviewed-$language-filled.pdf" \
    --form T5007 --edition T5007-2026 --language "$language" --database "$database" \
    > "$run_dir/t5007-reviewed-$language-fill.json"
  uv run --active python -m cra_forms read \
    --pdf "$run_dir/t5007-reviewed-$language-filled.pdf" --database "$database" \
    --field T5007:T5007-2026:box:12:0:identifier \
    --field T5007:T5007-2026:box:13:0:text \
    --field T5007:T5007-2026:box:10:0:decimal \
    --field T5007:T5007-2026:box:11:0:decimal \
    --field T5007:T5007-2026:field_key:recipient_first_name:0:text \
    --field T5007:T5007-2026:field_key:recipient_initials:0:text \
    --field T5007:T5007-2026:field_key:recipient_last_name:0:text \
    --field T5007:T5007-2026:field_key:recipient_address:0:text \
    --field T5007:T5007-2026:field_key:payer_name_address:0:text \
    --field T5007:T5007-2026:field_key:tax_year:0:year \
    > "$run_dir/t5007-reviewed-$language-readback.json"
}

run_t5007_reviewed en "$t5007_en_pdf" \
  data/sources/t5007/t5007-fill-26e.manifest.json \
  specs/examples/t5007-box10-box11.en.json
run_t5007_reviewed fr "$t5007_fr_pdf" \
  data/sources/t5007/t5007-fill-26f.manifest.json \
  specs/examples/t5007-box10-box11.fr.json

python - "$run_dir" <<'PY'
import json
import sqlite3
import sys
from pathlib import Path

run_dir = Path(sys.argv[1])

def read_json(name):
    return json.loads((run_dir / name).read_text(encoding="utf-8"))

def read_request_values(name):
    return json.loads(Path(name).read_text(encoding="utf-8"))["values"]

def check_fields(name, language, expected):
    result = read_json(name)
    fields = {field.get("candidate_id", field.get("field_id")): field
              for field in result["fields"]}
    for field_id, expected_value in expected.items():
        field = fields[field_id]
        assert field["value"] == expected_value, (field_id, field["value"])
        assert field.get("language") == language, (field_id, field.get("language"))
        evidence = field.get("evidence", [])
        assert evidence and evidence[0].get("bbox"), field_id
        assert field.get("description_candidate", field.get("description")), field_id

check_fields("t1-en-readback.json", "en", {
    "xfa:00001": "Codex",
    "xfa:00002": "Pipeline",
    "xfa:00007": "BC",
    "xfa:00044": "1234.56",
    "xfa:00287": "2025-04-21",
})
check_fields("t1-fr-readback.json", "fr", {
    "xfa:00001": "Codex",
    "xfa:00002": "Pipeline",
    "xfa:00007": "1",
    "xfa:00044": "1234.56",
    "xfa:00287": "2025-04-21",
})
check_fields("t2201-en-readback.json", "en", {
    "xfa:00003": "Alex", "xfa:00004": "Example", "xfa:00007": "Ottawa",
})
check_fields("t2201-fr-readback.json", "fr", {
    "xfa:00003": "Alex", "xfa:00004": "Example", "xfa:00007": "Ottawa",
})
check_fields("t4-en-readback.json", "en", {
    "xfa:00001": "Example Employer Inc.", "xfa:00003": "123456789RP0001",
    "xfa:00011": "42000.50", "xfa:00012": "8200.00",
})
check_fields("t4-fr-readback.json", "fr", {
    "xfa:00001": "Exemple Employeur Inc.", "xfa:00003": "123456789RP0001",
    "xfa:00011": "42000.50", "xfa:00012": "8200.00",
})
check_fields("t4a-en-readback.json", "en", {
    "xfa:00001": "Example Payer Inc.", "xfa:00004": "42000.50",
    "xfa:00005": "8200.00",
})
check_fields("t4a-fr-readback.json", "fr", {
    "xfa:00001": "Payeur Exemple Inc.", "xfa:00003": "42000.50",
    "xfa:00004": "8200.00",
})
check_fields("t4fhsa-en-readback.json", "en", {
    "xfa:00002": "8000.00", "xfa:00003": "0.00",
    "xfa:00008": "123.45", "xfa:00016": "Example FHSA Issuer",
})
check_fields("t4fhsa-fr-readback.json", "fr", {
    "xfa:00002": "8000.00", "xfa:00003": "0.00",
    "xfa:00008": "123.45", "xfa:00016": "Émetteur CELIAPP Exemple",
})
check_fields("t4rsp-en-readback.json", "en", {
    "xfa:00006": "1234.56", "xfa:00010": "80.00",
    "xfa:00024": "Example RRSP Issuer",
})
check_fields("t4rsp-fr-readback.json", "fr", {
    "xfa:00006": "1234.56", "xfa:00010": "80.00",
    "xfa:00024": "Émetteur REER Exemple",
})
check_fields("t4rif-en-readback.json", "en", {
    "xfa:00003": "1234.56", "xfa:00009": "180.00",
    "xfa:00020": "Example RRIF Issuer",
})
check_fields("t4rif-fr-readback.json", "fr", {
    "xfa:00003": "1234.56", "xfa:00009": "180.00",
    "xfa:00020": "Émetteur FERR Exemple",
})
check_fields("t4e-en-readback.json", "en", {
    "xfa:00003": "1234.56", "xfa:00008": "80.00",
    "xfa:00024": "Example Employment Insurance Commission",
})
check_fields("t4e-fr-readback.json", "fr", {
    "xfa:00003": "1234.56", "xfa:00008": "80.00",
    "xfa:00024": "Commission d'assurance-emploi Exemple",
})
check_fields("t2202-en-readback.json", "en", {
    "xfa:00001": "2025", "xfa:00002": "Example University, 100 Campus Way, Ottawa ON K1A 0A1",
    "xfa:00005": "Computer Science", "xfa:00006": "STU-12345",
    "xfa:00007": "000000001", "xfa:00008": "RT", "xfa:00009": "0001",
    "xfa:00012": "000000000", "xfa:00013": "2501", "xfa:00014": "2504",
    "xfa:00015": "2", "xfa:00016": "4", "xfa:00017": "1234.56",
    "xfa:00036": "2025", "xfa:00037": "Example University, 100 Campus Way, Ottawa ON K1A 0A1",
    "xfa:00040": "Computer Science", "xfa:00041": "STU-12345",
    "xfa:00042": "000000001", "xfa:00043": "RT", "xfa:00044": "0001",
    "xfa:00047": "000000000", "xfa:00048": "2501", "xfa:00049": "2504",
    "xfa:00050": "2", "xfa:00051": "4", "xfa:00052": "1234.56",
})
check_fields("t2202-fr-readback.json", "fr", {
    "xfa:00001": "2025", "xfa:00002": "Université Exemple, 100 chemin du Campus, Ottawa ON K1A 0A1",
    "xfa:00005": "Informatique", "xfa:00006": "ETU-12345",
    "xfa:00007": "000000001", "xfa:00008": "RT", "xfa:00009": "0001",
    "xfa:00012": "000000000", "xfa:00013": "2501", "xfa:00014": "2504",
    "xfa:00015": "2", "xfa:00016": "4", "xfa:00017": "1234.56",
    "xfa:00036": "2025", "xfa:00037": "Université Exemple, 100 chemin du Campus, Ottawa ON K1A 0A1",
    "xfa:00040": "Informatique", "xfa:00041": "ETU-12345",
    "xfa:00042": "000000001", "xfa:00043": "RT", "xfa:00044": "0001",
    "xfa:00047": "000000000", "xfa:00048": "2501", "xfa:00049": "2504",
    "xfa:00050": "2", "xfa:00051": "4", "xfa:00052": "1234.56",
})
check_fields("t5008-en-readback.json", "en", {
    "xfa:00010": "12.500", "xfa:00012": "CA0000000001",
    "xfa:00014": "1000.00", "xfa:00015": "1500.00",
    "xfa:00029": "12.500", "xfa:00031": "CA0000000001",
    "xfa:00033": "1000.00", "xfa:00034": "1500.00",
    "xfa:00048": "12.500", "xfa:00050": "CA0000000001",
    "xfa:00052": "1000.00", "xfa:00053": "1500.00",
})
check_fields("t5008-fr-readback.json", "fr", {
    "xfa:00010": "12.500", "xfa:00012": "CA0000000001",
    "xfa:00014": "1000.00", "xfa:00015": "1500.00",
    "xfa:00029": "12.500", "xfa:00031": "CA0000000001",
    "xfa:00033": "1000.00", "xfa:00034": "1500.00",
    "xfa:00048": "12.500", "xfa:00050": "CA0000000001",
    "xfa:00052": "1000.00", "xfa:00053": "1500.00",
})
check_fields("t5-en-readback.json", "en", {
    "xfa:00007": "1234.56", "xfa:00013": "123456789",
    "xfa:00022": "Example Investment Payer",
})
check_fields("t5-fr-readback.json", "fr", {
    "xfa:00007": "1234.56", "xfa:00013": "123456789",
    "xfa:00022": "Payeur de placements Exemple",
})
check_fields("t3-en-readback.json", "en", {
    "xfa:00003": "1234.56", "xfa:00004": "1000.00",
    "xfa:00029": "Example Family Trust",
})
check_fields("t3-fr-readback.json", "fr", {
    "xfa:00003": "1234.56", "xfa:00004": "1000.00",
    "xfa:00029": "Fiducie familiale Exemple",
})
for language in ("en", "fr"):
    description = read_json(f"t2201-{language}-description.json")["documents"][0]
    assert description["identity"]["source_form_id"] == "T2201", language
    assert description["identity"]["source_language"] == language, language
    for candidate in description["field_candidates"]:
        if candidate["candidate_id"] in {"xfa:00003", "xfa:00004", "xfa:00007"}:
            assert candidate["review_status"] == "review_required", language
            assert candidate["widget_candidates"][0]["display_bbox"], language
    for language in ("en", "fr"):
        description = read_json(f"t4-{language}-description.json")["documents"][0]
        assert description["identity"]["source_form_id"] == "T4", language
        assert description["identity"]["source_language"] == language, language
        candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
        for field_id in ("xfa:00001", "xfa:00003", "xfa:00011", "xfa:00012"):
            candidate = candidates[field_id]
            assert candidate["review_status"] == "review_required", (language, field_id)
            assert candidate["widget_candidates"][0]["display_bbox"], (language, field_id)
for language, field_ids in (("en", ("xfa:00001", "xfa:00004", "xfa:00005")),
                            ("fr", ("xfa:00001", "xfa:00003", "xfa:00004"))):
    description = read_json(f"t4a-{language}-description.json")["documents"][0]
    assert description["identity"]["source_form_id"] == "T4A", language
    assert description["identity"]["source_language"] == language, language
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id in field_ids:
        candidate = candidates[field_id]
        assert candidate["review_status"] == "review_required", (language, field_id)
        assert candidate["widget_candidates"][0]["display_bbox"], (language, field_id)
for language in ("en", "fr"):
    description = read_json(f"t4fhsa-{language}-description.json")["documents"][0]
    assert description["identity"]["source_form_id"] == "T4FHSA", language
    assert description["identity"]["source_language"] == language, language
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, box in (("xfa:00002", "18"), ("xfa:00003", "20"),
                          ("xfa:00008", "30"), ("xfa:00016", "60")):
        candidate = candidates[field_id]
        assert candidate["review_status"] == "review_required", (language, field_id)
        assert candidate["widget_candidates"][0]["display_bbox"], (language, field_id)
        assert any(ref["reference_kind"] == "box" and ref["identifier"] == box
                   for ref in candidate["printed_reference_candidates"]), (language, field_id)
for language in ("en", "fr"):
    description = read_json(f"t4rsp-{language}-description.json")["documents"][0]
    assert description["identity"]["source_form_id"] == "T4RSP", language
    assert description["identity"]["source_language"] == language, language
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, box in (("xfa:00006", "22"), ("xfa:00010", "30"), ("xfa:00024", "60")):
        candidate = candidates[field_id]
        assert candidate["review_status"] == "review_required", (language, field_id)
        assert candidate["widget_candidates"][0]["display_bbox"], (language, field_id)
        assert any(ref["reference_kind"] == "box" and ref["identifier"] == box
                   for ref in candidate["printed_reference_candidates"]), (language, field_id)
for language in ("en", "fr"):
    description = read_json(f"t4rif-{language}-description.json")["documents"][0]
    assert description["identity"]["source_form_id"] == "T4RIF", language
    assert description["identity"]["source_language"] == language, language
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, box in (("xfa:00003", "16"), ("xfa:00009", "28"), ("xfa:00020", "60")):
        candidate = candidates[field_id]
        assert candidate["review_status"] == "review_required", (language, field_id)
        assert candidate["widget_candidates"][0]["display_bbox"], (language, field_id)
        assert any(ref["reference_kind"] == "box" and ref["identifier"] == box
                   for ref in candidate["printed_reference_candidates"]), (language, field_id)
for language in ("en", "fr"):
    description = read_json(f"t4e-{language}-description.json")["documents"][0]
    assert description["identity"]["source_form_id"] == "T4E", language
    assert description["identity"]["source_language"] == language, language
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, box in (("xfa:00003", "14"), ("xfa:00008", "22")):
        candidate = candidates[field_id]
        assert candidate["review_status"] == "review_required", (language, field_id)
        assert candidate["widget_candidates"][0]["display_bbox"], (language, field_id)
        assert any(ref["reference_kind"] == "box" and ref["identifier"] == box
                   for ref in candidate["printed_reference_candidates"]), (language, field_id)
    assert candidates["xfa:00024"]["review_status"] == "review_required", language
    assert candidates["xfa:00024"]["widget_candidates"][0]["display_bbox"], language
for language in ("en", "fr"):
    description = read_json(f"t5008-{language}-description.json")["documents"][0]
    assert description["identity"]["source_form_id"] == "T5008", language
    assert description["identity"]["source_language"] == language, language
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, box in (("xfa:00010", "16"), ("xfa:00012", "18"),
                          ("xfa:00014", "20"), ("xfa:00015", "21")):
        candidate = candidates[field_id]
        assert candidate["review_status"] == "review_required", (language, field_id)
        assert candidate["widget_candidates"][0]["display_bbox"], (language, field_id)
        assert any(ref["reference_kind"] == "box" and ref["identifier"] == box
                   for ref in candidate["printed_reference_candidates"]), (language, field_id)
for language in ("en", "fr"):
    description = read_json(f"t5-{language}-description.json")["documents"][0]
    assert description["identity"]["source_form_id"] == "T5", language
    assert description["identity"]["source_language"] == language, language
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, box in (("xfa:00007", "13"), ("xfa:00013", "22")):
        candidate = candidates[field_id]
        assert candidate["review_status"] == "review_required", (language, field_id)
        assert candidate["widget_candidates"][0]["display_bbox"], (language, field_id)
        assert any(ref["reference_kind"] == "box" and ref["identifier"] == box
                   for ref in candidate["printed_reference_candidates"]), (language, field_id)
for language in ("en", "fr"):
    description = read_json(f"t3-{language}-description.json")["documents"][0]
    assert description["identity"]["source_form_id"] == "T3", language
    assert description["identity"]["source_language"] == language, language
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, box in (("xfa:00003", "49"), ("xfa:00004", "50")):
        candidate = candidates[field_id]
        assert candidate["review_status"] == "review_required", (language, field_id)
        assert candidate["widget_candidates"][0]["display_bbox"], (language, field_id)
        assert any(ref["reference_kind"] == "box" and ref["identifier"] == box
                   for ref in candidate["printed_reference_candidates"]), (language, field_id)
check_fields("t1-s3-en-readback.json", "en", {
    "xfa:00005": "2",
    "xfa:00012": "9",
    "xfa:00015": "3",
    "xfa:00018": "2024",
    "xfa:00023": "1234.56",
    "xfa:00062": "2025-04-21",
})
check_fields("t1-s3-fr-readback.json", "fr", {
    "xfa:00005": "1",
    "xfa:00012": "1",
    "xfa:00015": "3",
    "xfa:00018": "2024",
    "xfa:00023": "1234.56",
    "xfa:00062": "2025-04-21",
})
check_fields("t2-en-readback.json", "en", {
    "T2:T2-2025-and-later-2026-05-04:line:011:0:text": "123 Example Street",
})
check_fields("t2-fr-readback.json", "fr", {
    "T2:T2-2025-and-later-2026-05-04:line:011:0:text": "Rue Exemple 123",
})
check_fields("t2-s101-en-readback.json", "en", {
    "xfa:00001": "Example Opening Corporation",
    "xfa:00002": "123456789RC0001",
    "xfa:00004": "1000",
    "xfa:00005": "1234.56",
})
check_fields("t2-s101-fr-readback.json", "fr", {
    "xfa:00001": "Société exemple bilan d'ouverture",
    "xfa:00002": "123456789RC0001",
    "xfa:00004": "1000",
    "xfa:00005": "1234.56",
})
check_fields("t2-s11-en-readback.json", "en", {
    "xfa:00002": "Example Corporation", "xfa:00003": "000000000RC0001",
    "xfa:00005": "1", "xfa:00006": "1250.00",
})
check_fields("t2-s11-fr-readback.json", "fr", {
    "xfa:00002": "Société exemple", "xfa:00003": "000000000RC0001",
    "xfa:00005": "1", "xfa:00006": "1250.00",
})
check_fields("t2-s14-en-readback.json", "en", {
    "xfa:00002": "Example Corporation", "xfa:00003": "000000000RC0001",
    "xfa:00005": "Example Recipient Ltd.", "xfa:00089": "Later Row Recipient Inc.",
    "xfa:00091": "275.50",
})
check_fields("t2-s14-fr-readback.json", "fr", {
    "xfa:00002": "Société exemple", "xfa:00003": "000000000RC0001",
    "xfa:00005": "Bénéficiaire exemple Ltée", "xfa:00089": "Bénéficiaire ligne éloignée Inc.",
    "xfa:00091": "275.50",
})
check_fields("t2-s9-en-readback.json", "en", {
    "xfa:00002": "Example Corporation", "xfa:00003": "000000000RC0001",
    "xfa:00005": "Example Related Corporation",
    "xfa:00122": "Example Associated Corporation", "xfa:00130": "125000.00",
})
check_fields("t2-s9-fr-readback.json", "fr", {
    "xfa:00002": "Société exemple", "xfa:00003": "000000000RC0001",
    "xfa:00005": "Société liée exemple", "xfa:00122": "Société associée exemple",
    "xfa:00130": "125000.00",
})
check_fields("t2-s44-en-readback.json", "en", {
    "xfa:00002": "Example Transferee Corporation", "xfa:00003": "000000000RC0001",
    "xfa:00005": "First Transferor Inc.", "xfa:00006": "000000001RC0001",
    "xfa:00007": "2025-07-15", "xfa:00068": "Twenty Second Transferor Ltd.",
    "xfa:00069": "000000022RC0001", "xfa:00070": "2025-12-31",
})
check_fields("t2-s44-fr-readback.json", "fr", {
    "xfa:00002": "Société cessionnaire exemple", "xfa:00003": "000000000RC0001",
    "xfa:00005": "Premier cédant inc.", "xfa:00006": "000000001RC0001",
    "xfa:00007": "2025-07-15", "xfa:00068": "Vingt-deuxième cédant ltée",
    "xfa:00069": "000000022RC0001", "xfa:00070": "2025-12-31",
})
check_fields("t2-s29-en-readback.json", "en", {
    "xfa:00002": "Example Corporation", "xfa:00003": "000000000RC0001",
    "xfa:00007": "Example Non-Resident Payee Inc.", "xfa:00009": "0040",
    "xfa:00010": "1250.75", "xfa:00055": "Later Non-Resident Payee Ltd.",
    "xfa:00057": "0002", "xfa:00058": "250.00",
})
check_fields("t2-s29-fr-readback.json", "fr", {
    "xfa:00002": "Société exemple", "xfa:00003": "000000000RC0001",
    "xfa:00007": "Bénéficiaire non résident exemple inc.", "xfa:00009": "0040",
    "xfa:00010": "1250.75", "xfa:00055": "Autre bénéficiaire non résident ltée",
    "xfa:00057": "0002", "xfa:00058": "250.00",
})
check_fields("t2-s19-en-readback.json", "en", {
    "xfa:00002": "Example Corporation", "xfa:00003": "000000000RC0001",
    "xfa:00005": "Class A common shares", "xfa:00006": "75",
    "xfa:00047": "Class B preferred shares", "xfa:00048": "25",
})
check_fields("t2-s19-fr-readback.json", "fr", {
    "xfa:00002": "Société Exemple", "xfa:00003": "000000000RC0001",
    "xfa:00005": "Actions ordinaires de catégorie A", "xfa:00006": "75",
    "xfa:00047": "Actions privilégiées de catégorie B", "xfa:00048": "25",
})
check_fields("t2-s22-en-readback.json", "en", {
    "xfa:00002": "Example Corporation", "xfa:00003": "000000000RC0001",
    "xfa:00005": "Example Family Trust", "xfa:00006": "100 River Road, Ottawa ON K1A 0A1",
    "xfa:00007": "Morgan Trustee", "xfa:00047": "Later Family Trust",
    "xfa:00048": "200 Lake Avenue, Ottawa ON K1A 0A2", "xfa:00049": "Riley Trustee",
})
check_fields("t2-s22-fr-readback.json", "fr", {
    "xfa:00002": "Société Exemple", "xfa:00003": "000000000RC0001",
    "xfa:00005": "Fiducie familiale Exemple",
    "xfa:00006": "100, rue de la Rivière, Ottawa ON K1A 0A1",
    "xfa:00007": "Morgan Fiduciaire", "xfa:00047": "Autre fiducie familiale",
    "xfa:00048": "200, avenue du Lac, Ottawa ON K1A 0A2", "xfa:00049": "Riley Fiduciaire",
})
check_fields("t2-s302-en-readback.json", "en", {
    "xfa:00002": "Example Corporation", "xfa:00003": "000000000RC0001",
    "xfa:00005": "NL-FVI-000001", "xfa:00006": "1250.75",
    "xfa:00041": "NL-FVI-000019", "xfa:00042": "9876.50",
})
check_fields("t2-s302-fr-readback.json", "fr", {
    "xfa:00002": "Société Exemple", "xfa:00004": "000000000RC0001",
    "xfa:00005": "NL-FVI-000001", "xfa:00006": "1250.75",
    "xfa:00041": "NL-FVI-000019", "xfa:00042": "9876.50",
})
check_fields("t2-s303-en-readback.json", "en", {
    "xfa:00002": "Example Corporation", "xfa:00003": "000000000RC0001",
    "xfa:00005": "NL-DETC-000001", "xfa:00006": "1250.75",
    "xfa:00013": "NL-DETC-000005", "xfa:00014": "250.00",
})
check_fields("t2-s303-fr-readback.json", "fr", {
    "xfa:00002": "Société Exemple", "xfa:00003": "000000000RC0001",
    "xfa:00005": "NL-DETC-000001", "xfa:00006": "1250.75",
    "xfa:00011": "NL-DETC-000004", "xfa:00012": "250.00",
})
check_fields("t2-s306-en-readback.json", "en", {
    "xfa:00002": "Example Related Corporation", "xfa:00003": "000000001RC0001",
    "xfa:00004": "1250000.00", "xfa:00035": "Twelfth Group Corporation",
    "xfa:00036": "000000012RC0001", "xfa:00037": "3750000.00",
})
check_fields("t2-s306-fr-readback.json", "fr", {
    "xfa:00002": "Société liée exemple", "xfa:00003": "000000001RC0001",
    "xfa:00004": "1250000.00", "xfa:00035": "Douzième société du groupe",
    "xfa:00036": "000000012RC0001", "xfa:00037": "3750000.00",
})
check_fields("t2-s430-en-readback.json", "en", {
    "xfa:00006": "SkilledTradesBC-000001", "xfa:00007": "Welding Foundations",
    "xfa:00008": "21000.00", "xfa:00009": "10500.00", "xfa:00010": "5250.00",
    "xfa:00021": "SkilledTradesBC-000004", "xfa:00022": "Industrial Mechanics",
    "xfa:00023": "10000.00", "xfa:00024": "5000.00", "xfa:00025": "5000.00",
    "xfa:00125": "SkilledTradesBC-000601", "xfa:00126": "Shipbuilding Apprenticeship",
    "xfa:00127": "20000.00", "xfa:00128": "10000.00", "xfa:00129": "7875.00",
    "xfa:00140": "SkilledTradesBC-000604", "xfa:00141": "Marine Welding",
    "xfa:00142": "12000.00", "xfa:00143": "6000.00", "xfa:00144": "6000.00",
})
check_fields("t2-s430-fr-readback.json", "fr", {
    "xfa:00006": "SkilledTradesBC-000001", "xfa:00007": "Soudage général",
    "xfa:00008": "21000.00", "xfa:00009": "10500.00", "xfa:00010": "5250.00",
    "xfa:00021": "SkilledTradesBC-000004", "xfa:00022": "Mécanique industrielle",
    "xfa:00023": "10000.00", "xfa:00024": "5000.00", "xfa:00025": "5000.00",
    "xfa:00125": "SkilledTradesBC-000601", "xfa:00126": "Apprentissage en construction navale",
    "xfa:00127": "20000.00", "xfa:00128": "10000.00", "xfa:00129": "7875.00",
    "xfa:00140": "SkilledTradesBC-000604", "xfa:00141": "Soudage maritime",
    "xfa:00142": "12000.00", "xfa:00143": "6000.00", "xfa:00144": "6000.00",
})
for language, expected in (
    ("en", {"xfa:00005": "Relationship code (see note) (row 1)",
             "xfa:00006": "Payments (row 1)"}),
    ("fr", {"xfa:00005": "Code de lien (voir la remarque) (ligne 1)",
             "xfa:00006": "Paiements (ligne 1)"}),
):
    description = read_json(f"t2-s11-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, expected in (
    ("en", {"xfa:00005": "Transferor corporation's name (row 1)",
             "xfa:00007": "Date of transfer (YYYY/MM/DD) (row 1)",
             "xfa:00068": "Transferor corporation's name (row 22)",
             "xfa:00070": "Date of transfer (YYYY/MM/DD) (row 22)"}),
    ("fr", {"xfa:00005": "Raison sociale de la société cédante (ligne 1)",
             "xfa:00007": "Date du transfert (AAAA/MM/JJ) (ligne 1)",
             "xfa:00068": "Raison sociale de la société cédante (ligne 22)",
             "xfa:00070": "Date du transfert (AAAA/MM/JJ) (ligne 22)"}),
):
    description = read_json(f"t2-s44-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, expected in (
    ("en", {"xfa:00007": "Name (list each payee separately) (row 1)",
             "xfa:00009": "Payment code (see note 1) (row 1)",
             "xfa:00055": "Name (list each payee separately) (row 13)",
             "xfa:00057": "Payment code (see note 1) (row 13)"}),
    ("fr", {"xfa:00007": "Nom (inscrire chaque bénéficiaire séparément) (ligne 1)",
             "xfa:00009": "Code de paiement (voir la remarque 1) (ligne 1)",
             "xfa:00055": "Nom (inscrire chaque bénéficiaire séparément) (ligne 13)",
             "xfa:00057": "Code de paiement (voir la remarque 1) (ligne 13)"}),
):
    description = read_json(f"t2-s29-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
    assert candidates["xfa:00009"]["value_type_candidate"] == "identifier", language
    assert candidates["xfa:00057"]["value_type_candidate"] == "identifier", language
for language, expected in (
    ("en", {"xfa:00005": "Class of shares (row 1)",
             "xfa:00006": "Percentage owned by non-residents (row 1)",
             "xfa:00047": "Class of shares (row 22)",
             "xfa:00048": "Percentage owned by non-residents (row 22)"}),
    ("fr", {"xfa:00005": "Catégorie d'actions (ligne 1)",
             "xfa:00006": "Pourcentage détenu par des non-résidents (ligne 1)",
             "xfa:00047": "Catégorie d'actions (ligne 22)",
             "xfa:00048": "Pourcentage détenu par des non-résidents (ligne 22)"}),
):
    description = read_json(f"t2-s19-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, expected in (
    ("en", {"xfa:00005": "Name of non-resident discretionary trust (row 1)",
             "xfa:00006": "Mailing address (row 1)",
             "xfa:00007": "Name of trustee (row 1)",
             "xfa:00047": "Name of non-resident discretionary trust (row 15)",
             "xfa:00048": "Mailing address (row 15)",
             "xfa:00049": "Name of trustee (row 15)"}),
    ("fr", {"xfa:00005": "Nom de la fiducie non résidente à pouvoir discrétionnaire (ligne 1)",
             "xfa:00006": "Adresse postale (ligne 1)",
             "xfa:00007": "Nom du fiduciaire (ligne 1)",
             "xfa:00047": "Nom de la fiducie non résidente à pouvoir discrétionnaire (ligne 15)",
             "xfa:00048": "Adresse postale (ligne 15)",
             "xfa:00049": "Nom du fiduciaire (ligne 15)"}),
):
    description = read_json(f"t2-s22-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, expected in (
    ("en", {"xfa:00005": "Certficate number (row 1)",
             "xfa:00006": "Amount of the Newfoundland and Labrador film and video industry tax credit (row 1)",
             "xfa:00041": "Certficate number (row 19)",
             "xfa:00042": "Amount of the Newfoundland and Labrador film and video industry tax credit (row 19)"}),
    ("fr", {"xfa:00005": "Numéro du certificat (ligne 1)",
             "xfa:00006": "Montant du crédit d'impôt de Terre-Neuve-et-Labrador pour production cinématographique (ligne 1)",
             "xfa:00041": "Numéro du certificat (ligne 19)",
             "xfa:00042": "Montant du crédit d'impôt de Terre-Neuve-et-Labrador pour production cinématographique (ligne 19)"}),
):
    description = read_json(f"t2-s302-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
    assert candidates["xfa:00005"]["value_type_candidate"] == "identifier", language
    assert candidates["xfa:00041"]["value_type_candidate"] == "identifier", language
for language, expected in (
    ("en", {"xfa:00005": "Tax credit receipt number (row 2)",
             "xfa:00006": "Newfoundland and Labrador direct equity tax credit (row 2)",
             "xfa:00013": "Tax credit receipt number (row 6)",
             "xfa:00014": "Newfoundland and Labrador direct equity tax credit (row 6)"}),
    ("fr", {"xfa:00005": "Numéro du reçu du crédit d'impôt (ligne 1)",
             "xfa:00006": "Crédit d''impôt de Terre-Neuve-et- Labrador pour placements directs en capital de risque (ligne 1)",
             "xfa:00011": "Numéro du reçu du crédit d'impôt (ligne 4)",
             "xfa:00012": "Crédit d''impôt de Terre-Neuve-et- Labrador pour placements directs en capital de risque (ligne 4)"}),
):
    description = read_json(f"t2-s303-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    receipt_ids = ("xfa:00005", "xfa:00013") if language == "en" else ("xfa:00005", "xfa:00011")
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
    for field_id in receipt_ids:
        assert candidates[field_id]["value_type_candidate"] == "identifier", language
        assert candidates[field_id]["value_type_method"] == "xfa_receipt_number_label_v1", language
for language, expected in (
    ("en", {"xfa:00002": "Name of each corporation that is a member of the related group (row 1)",
             "xfa:00003": 'Business Number (if a corporation is not registered, enter "NR") (row 1)',
             "xfa:00004": "Allocation of capital deduction for the year $ (row 1)",
             "xfa:00035": "Name of each corporation that is a member of the related group (row 12)",
             "xfa:00036": 'Business Number (if a corporation is not registered, enter "NR") (row 12)',
             "xfa:00037": "Allocation of capital deduction for the year $ (row 12)"}),
    ("fr", {"xfa:00002": "Raison sociale de toutes les sociétés membres du groupe lié (ligne 1)",
             "xfa:00003": "Numéro d'entreprise (si la société n'est pas enregistrée, inscrivez « PE ») (ligne 1)",
             "xfa:00004": "Répartition de l'abattement de capital pour l'année $ (ligne 1)",
             "xfa:00035": "Raison sociale de toutes les sociétés membres du groupe lié (ligne 12)",
             "xfa:00036": "Numéro d'entreprise (si la société n'est pas enregistrée, inscrivez « PE ») (ligne 12)",
             "xfa:00037": "Répartition de l'abattement de capital pour l'année $ (ligne 12)"}),
):
    description = read_json(f"t2-s306-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
    for field_id in ("xfa:00003", "xfa:00036"):
        assert candidates[field_id]["value_type_candidate"] == "identifier", language
    for field_id in ("xfa:00004", "xfa:00037"):
        assert candidates[field_id]["value_type_candidate"] == "decimal", language
for language, expected in (
    ("en", {"xfa:00006": "A1 SkilledTradesBC identification number (or SIN or name of employee) (row 1)",
             "xfa:00010": "E1 Lesser of column D1 or $5,250 (row 1)",
             "xfa:00125": "A6 SkilledTradesBC identification number (or SIN or name of employee) (row 1)",
             "xfa:00129": "E6 Lesser of column D6 or $7,875 (row 1)",
             "xfa:00144": "E6 Lesser of column D6 or $7,875 (row 4)"}),
    ("fr", {"xfa:00006": "A1 Numéro d'identification du SkilledTradesBC (ou NAS ou nom de l'employé) (ligne 1)",
             "xfa:00010": "E1 Le moins élevé : colonne D1 ou 5 250 $ (ligne 1)",
             "xfa:00125": "A6 Numéro d'identification du SkilledTradesBC (ou NAS ou nom de l'employé) (ligne 1)",
             "xfa:00129": "E6 Le moins élevé : colonne D6 ou 7 875 $ (ligne 1)",
             "xfa:00144": "E6 Le moins élevé : colonne D6 ou 7 875 $ (ligne 4)"}),
):
    description = read_json(f"t2-s430-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, expected in (
    ("en", {
        "xfa:00014": "Amount of Nova Scotia R&D tax credit you originally calculated for the particular property you acquired, or the original user's tax credit where you acquired the property from a non-arm's-length party, as described in the note above (row 1)",
        "xfa:00016": "Amount from column 700 or 710, whichever is less (row 1)",
        "xfa:00026": "Amount of Nova Scotia R&D tax credit you originally calculated for the particular property you acquired, or the original user's tax credit where you acquired the property from a non-arm's-length party, as described in the note above (row 5)",
        "xfa:00028": "Amount from column 700 or 710, whichever is less (row 5)",
        "xfa:00045": "Amount determined by the formula (H × I) – J (using the columns on page 2) (row 1)",
        "xfa:00047": "Amount from column K or L, whichever is less (row 1)",
        "xfa:00057": "Amount determined by the formula (H × I) – J (using the columns on page 2) (row 5)",
        "xfa:00059": "Amount from column K or L, whichever is less (row 5)",
    }),
    ("fr", {
        "xfa:00014": "Montant du crédit d'impôt de la Nouvelle-Écosse pour la R&D calculé initialement à l'égard du bien particulier que la société a acquis (ou le crédit d'impôt de l'utilisateur initial, si vous avez acquis le bien d'une personne ayant un lien de dépendance avec vous, comme il est décrit à la remarque ci-dessus) (ligne 1)",
        "xfa:00016": "Le moins élevé des montants indiqués aux colonnes 700 et 710 (ligne 1)",
        "xfa:00026": "Montant du crédit d'impôt de la Nouvelle-Écosse pour la R&D calculé initialement à l'égard du bien particulier que la société a acquis (ou le crédit d'impôt de l'utilisateur initial, si vous avez acquis le bien d'une personne ayant un lien de dépendance avec vous, comme il est décrit à la remarque ci-dessus) (ligne 5)",
        "xfa:00028": "Le moins élevé des montants indiqués aux colonnes 700 et 710 (ligne 5)",
        "xfa:00045": "Montant calculé selon la formule (H x I) – J (utilisez les colonnes de la page 2) (ligne 1)",
        "xfa:00047": "Le moins élevé des montants aux colonnes K et L (ligne 1)",
        "xfa:00057": "Montant calculé selon la formule (H x I) – J (utilisez les colonnes de la page 2) (ligne 5)",
        "xfa:00059": "Le moins élevé des montants aux colonnes K et L (ligne 5)",
    }),
):
    description = read_json(f"t2-s340-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1", language
        assert candidate["value_type_candidate"] == "decimal", language
        assert candidate["dataset_status"] == "explicit_no_bind", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
    for field_id in ("xfa:00014", "xfa:00016", "xfa:00026", "xfa:00028",
                     "xfa:00045", "xfa:00047", "xfa:00057", "xfa:00059"):
        assert candidates[field_id]["review_status"] == "review_required", language
for language in ("en", "fr"):
    check_fields(f"t2-s340-{language}-readback.json", language, {
        "xfa:00014": "100.00", "xfa:00015": "80.00", "xfa:00016": "80.00",
        "xfa:00026": "50.00", "xfa:00027": "40.00", "xfa:00028": "40.00",
        "xfa:00045": "30.00", "xfa:00046": "30.00", "xfa:00047": "30.00",
        "xfa:00057": "20.00", "xfa:00058": "20.00", "xfa:00059": "20.00",
    })
for language, expected in (
    ("en", {
        "xfa:00001": ("Corporation's name.", "text"),
        "xfa:00002": ("Business number. 9 digits, 2 letters, and 4 digits.", "identifier"),
        "xfa:00004": ("Amount 1A. Line 400 of the T2 return.", "decimal"),
        "xfa:00006": ("Amount 1C. Line 428 of the T2 return.", "decimal"),
    }),
    ("fr", {
        "xfa:00001": ("Nom de la société.", "text"),
        "xfa:00002": ("Numéro d'entreprise. 9 chiffres, 2 lettres et 4 chiffres.", "identifier"),
        "xfa:00004": ("Montant 1A. Ligne 400 de la déclaration T2.", "decimal"),
        "xfa:00006": ("Montant 1C. Ligne 428 de la déclaration T2.", "decimal"),
    }),
):
    description = read_json(f"t2-s341-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, (label, value_type) in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["value_type_candidate"] == value_type, language
        assert candidate["review_status"] == "review_required", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, corporation in (("en", "Example Corporation"), ("fr", "Exemple Société")):
    check_fields(f"t2-s341-{language}-readback.json", language, {
        "xfa:00001": corporation,
        "xfa:00002": "123456789RC0001",
        "xfa:00004": "1234.56",
        "xfa:00006": "789.01",
    })
for language, expected in (
    ("en", {
        "xfa:00042": "Column 1. Amounts from column F1 in Part 4 of Schedule 7. Row 1.",
        "xfa:00045": "Column 4. Lesser of columns 1 and 2, if column 1 is negative, enter 0. Row 1.",
        "xfa:00050": "Column 1. Amounts from column F1 in Part 4 of Schedule 7. Row 3.",
        "xfa:00053": "Column 4. Lesser of columns 1 and 2, if column 1 is negative, enter 0. Row 3.",
        "xfa:00054": "Amount 2H. Column 1 minus column 2. If negative, enter 0. Totals.",
        "xfa:00055": "Amount 2I. Lesser of columns 1 and 2. If column 1 is negative, enter 0. Totals.",
    }),
    ("fr", {
        "xfa:00042": "Colonne 1. Montants de la colonne F1 de la section 4 de l'annexe 7. Rangée 1.",
        "xfa:00045": "Colonne 4. Le montant le moins élevé des colonnes 1 et 2, si le montant à la colonne 1 est négatif, inscrivez 0. Rangée 1.",
        "xfa:00050": "Colonne 1. Montants de la colonne F1 de la section 4 de l'annexe 7. Rangée 3.",
        "xfa:00053": "Colonne 4. Le montant le moins élevé des colonnes 1 et 2, si le montant à la colonne 1 est négatif, inscrivez 0. Rangée 3.",
        "xfa:00054": "Montant 2H. Colonne 3. Colonne 1 moins colonne 2. Si négatif, inscrivez 0. Totaux.",
        "xfa:00055": "Montant 2I. Colonne 4. Le montant le moins élevé des colonnes 1 et 2. Si le montant à la colonne 1 est négatif, inscrivez 0. Totaux.",
    }),
):
    description = read_json(f"t2-s346-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["value_type_candidate"] == "decimal", language
        assert candidate["review_status"] == "review_required", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, corporation in (("en", "Example Corporation"), ("fr", "Exemple Société")):
    check_fields(f"t2-s346-{language}-readback.json", language, {
        "xfa:00001": corporation, "xfa:00002": "123456789RC0001",
        "xfa:00042": "420.00", "xfa:00043": "430.00",
        "xfa:00044": "440.00", "xfa:00045": "450.00",
        "xfa:00050": "500.00", "xfa:00051": "510.00",
        "xfa:00052": "520.00", "xfa:00053": "530.00",
        "xfa:00054": "540.00", "xfa:00055": "550.00",
    })
for language, expected in (
    ("en", {
        "xfa:00018": "Certificate number (row 9)",
        "xfa:00019": "Nova Scotia digital media tax credit (row 9)",
        "xfa:00052": "Certificate number (row 26)",
        "xfa:00053": "Nova Scotia digital media tax credit (row 26)",
    }),
    ("fr", {
        "xfa:00018": "Numéro du certificat (ligne 9)",
        "xfa:00019": "Crédit d'impôt de la Nouvelle-Écosse pour médias numériques (ligne 9)",
        "xfa:00052": "Numéro du certificat (ligne 26)",
        "xfa:00053": "Crédit d'impôt de la Nouvelle-Écosse pour médias numériques (ligne 26)",
    }),
):
    description = read_json(f"t2-s347-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1", language
        assert candidate["value_type_candidate"] == (
            "identifier" if field_id in {"xfa:00018", "xfa:00052"} else "decimal"
        ), language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, corporation in (("en", "Example Corporation"), ("fr", "Exemple Société")):
    check_fields(f"t2-s347-{language}-readback.json", language, {
        "xfa:00001": corporation, "xfa:00002": "123456789RC0001",
        "xfa:00004": "0000000002", "xfa:00005": "100.00",
        "xfa:00018": "0000000009", "xfa:00019": "900.00",
        "xfa:00052": "0000000026", "xfa:00053": "2600.00",
        "xfa:00054": "3600.00",
    })
for language, expected in (
    ("en", {
        "xfa:00005": ("Amount of Nova Scotia venture capital tax credit (row 1)", "decimal"),
        "xfa:00013": ("Amount of Nova Scotia venture capital tax credit (row 5)", "decimal"),
        "xfa:00022": ("Line 160. Credit claimed in the current year. Enter on line 563 of Schedule 5, Tax Calculation Supplementary – Corporations.", "decimal"),
        "xfa:00028": ("Line 901. Credit to be applied. First previous tax year.", "decimal"),
        "xfa:00049": ("Credit available for carryforward for the current tax year.", "decimal"),
    }),
    ("fr", {
        "xfa:00005": ("Montant du crédit pour le capital de risque de la Nouvelle-Écosse (ligne 1)", "decimal"),
        "xfa:00013": ("Montant du crédit pour le capital de risque de la Nouvelle-Écosse (ligne 5)", "decimal"),
        "xfa:00022": ("Ligne 160. Crédit demandé dans l'année courante. Inscrivez-le à la ligne 563 de l'annexe 5, Calcul supplémentaire de l'impôt – Sociétés.", "decimal"),
    }),
):
    description = read_json(f"t2-s350-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, (label, value_type) in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["value_type_candidate"] == value_type, language
        assert candidate["review_status"] == "review_required", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, corporation in (("en", "Example Corporation"), ("fr", "Exemple Société")):
    check_fields(f"t2-s350-{language}-readback.json", language, {
        "xfa:00001": corporation, "xfa:00002": "123456789RC0001",
        "xfa:00003": "2025-12-31", "xfa:00004": "0000000001",
        "xfa:00005": "1200.00", "xfa:00012": "0000000005",
        "xfa:00013": "800.00", "xfa:00014": "2000.00",
        "xfa:00015": "2000.00", "xfa:00022": "1000.00",
        "xfa:00023": "600.00", "xfa:00027": "2024-12-31",
        "xfa:00028": "100.00", "xfa:00029": "2023-12-31",
        "xfa:00030": "200.00", "xfa:00031": "2022-12-31",
        "xfa:00032": "300.00", "xfa:00033": "600.00",
        "xfa:00048": "2025-12-31", "xfa:00049": "400.00",
        "xfa:00050": "400.00",
    })
for language, expected in (
    ("en", {
        "xfa:00004": ("Line 100. Certificate number. Row 1.", "identifier"),
        "xfa:00005": ("Line 200. Amount of Nova Scotia digital animation tax credit. Row 1.", "decimal"),
        "xfa:00040": ("Line 100. Certificate number. Row 19.", "identifier"),
        "xfa:00041": ("Line 200. Amount of Nova Scotia digital animation tax credit. Row 19.", "decimal"),
    }),
    ("fr", {
        "xfa:00004": ("Ligne 100. Numéro du certificat. Rangée 1.", "identifier"),
        "xfa:00005": ("Ligne 200. Montant du crédit d'impôt de la Nouvelle-Écosse pour l'animation numérique. Rangée 1.", "decimal"),
        "xfa:00040": ("Ligne 100. Numéro du certificat. Rangée 19.", "identifier"),
        "xfa:00041": ("Ligne 200. Montant du crédit d'impôt de la Nouvelle-Écosse pour l'animation numérique. Rangée 19.", "decimal"),
    }),
):
    description = read_json(f"t2-s348-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, (label, value_type) in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["value_type_candidate"] == value_type, language
        assert candidate["review_status"] == "review_required", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, corporation in (("en", "Example Corporation"), ("fr", "Exemple Société")):
    check_fields(f"t2-s348-{language}-readback.json", language, {
        "xfa:00001": corporation, "xfa:00002": "123456789RC0001",
        "xfa:00004": "0000000001", "xfa:00005": "100.00",
        "xfa:00040": "0000000019", "xfa:00041": "1900.00",
        "xfa:00042": "2000.00",
    })
for language, expected in (
    ("en", {
        "xfa:00003": ("Tax year-end date. Year 4 digits. Month 2 digits. Day 2 digits.", "date"),
        "xfa:00004": ("Tax credit certificate number (row 1)", "identifier"),
        "xfa:00005": ("Amount of Nova Scotia innovation equity tax credit (row 1)", "decimal"),
        "xfa:00012": ("Tax credit certificate number (row 5)", "identifier"),
        "xfa:00013": ("Amount of Nova Scotia innovation equity tax credit (row 5)", "decimal"),
        "xfa:00015": ("Line 100. Current-year credit earned. Amount A from Part 1.", "decimal"),
        "xfa:00027": ("Tax year in which to apply the credit. First previous tax year ending on. Year 4 digits. Month 2 digits. Day 2 digits.", "date"),
        "xfa:00028": ("Line 901. Credit to be applied, first previous tax year.", "decimal"),
        "xfa:00048": ("Year of origin. Current tax year ending on. Year 4 digits. Month 2 digits. Day 2 digits.", "date"),
        "xfa:00049": ("Credit available for carryforward. Current tax year.", "decimal"),
        "xfa:00050": ("Amount G. Total. Equals line 200 in Part 2.", "decimal"),
    }),
    ("fr", {
        "xfa:00003": ("Fin de l'année d'imposition. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.", "date"),
        "xfa:00004": ("Numéro de certificat de crédit d'impôt (ligne 1)", "text"),
        "xfa:00005": ("Montant du crédit pour placements en capital de risque pour l'innovation de la Nouvelle-Écosse (ligne 1)", "decimal"),
        "xfa:00012": ("Numéro de certificat de crédit d'impôt (ligne 5)", "text"),
        "xfa:00013": ("Montant du crédit pour placements en capital de risque pour l'innovation de la Nouvelle-Écosse (ligne 5)", "decimal"),
        "xfa:00015": ("Ligne 100. Crédit gagné dans l'année courante. Montant A de la section 1.", "decimal"),
        "xfa:00027": ("Année d'imposition à laquelle vous appliquez le crédit. Première année d'imposition précédente se terminant le. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.", "date"),
        "xfa:00028": ("Ligne 901. Crédit à appliquer. Première année d'imposition précédente.", "decimal"),
        "xfa:00048": ("Année d'origine. Année d'imposition courante se terminant le. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.", "date"),
        "xfa:00049": ("Crédit disponible à reporter à une année suivante. Année d'imposition courante.", "decimal"),
        "xfa:00050": ("Montant G. Total. Égal à la ligne 200 de la section 2.", "decimal"),
    }),
):
    description = read_json(f"t2-s349-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, (label, value_type) in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["value_type_candidate"] == value_type, language
        assert candidate["review_status"] == "review_required", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
        if value_type == "decimal":
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate", language
for language, corporation in (("en", "Example Corporation"), ("fr", "Exemple Société")):
    check_fields(f"t2-s349-{language}-readback.json", language, {
        "xfa:00001": corporation, "xfa:00002": "123456789RC0001",
        "xfa:00003": "2025-12-31", "xfa:00004": "0000000001",
        "xfa:00005": "1200.00", "xfa:00012": "0000000005",
        "xfa:00013": "800.00", "xfa:00014": "2000.00",
        "xfa:00015": "2000.00", "xfa:00022": "1000.00",
        "xfa:00023": "600.00", "xfa:00027": "2024-12-31",
        "xfa:00028": "100.00", "xfa:00029": "2023-12-31",
        "xfa:00030": "200.00", "xfa:00031": "2022-12-31",
        "xfa:00032": "300.00", "xfa:00033": "600.00",
        "xfa:00048": "2025-12-31", "xfa:00049": "400.00",
        "xfa:00050": "400.00",
    })
for language, expected in (
    ("en", {
        "xfa:00004": ("Line 100. Certificate number. Row 1.", "identifier"),
        "xfa:00005": ("Line 200. Amount of Nova Scotia capital investment tax credit. Row 1.", "decimal"),
        "xfa:00040": ("Line 100. Certificate number. Row 19.", "identifier"),
        "xfa:00041": ("Line 200. Amount of Nova Scotia capital investment tax credit. Row 19.", "decimal"),
    }),
    ("fr", {
        "xfa:00004": ("Ligne 100. Numéro du certificat. Rangée 1.", "identifier"),
        "xfa:00005": ("Ligne 200. Montant du crédit d'impôt de la Nouvelle-Écosse à l'investissement. Rangée 1.", "decimal"),
        "xfa:00040": ("Ligne 100. Numéro du certificat. Rangée 19.", "identifier"),
        "xfa:00041": ("Ligne 200. Montant du crédit d'impôt de la Nouvelle-Écosse à l'investissement. Rangée 19.", "decimal"),
    }),
):
    description = read_json(f"t2-s351-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, (label, value_type) in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["value_type_candidate"] == value_type, language
        assert candidate["review_status"] == "review_required", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, corporation in (("en", "Example Corporation"), ("fr", "Exemple Société")):
    check_fields(f"t2-s351-{language}-readback.json", language, {
        "xfa:00001": corporation, "xfa:00002": "123456789RC0001",
        "xfa:00004": "0000000001", "xfa:00005": "100.00",
        "xfa:00040": "0000000019", "xfa:00041": "1900.00",
        "xfa:00042": "2000.00",
    })
for language, expected in (
    ("en", {
        "xfa:00004": ("Line 110. Capital for the year. Amount from line 190 or 290 of Schedule 38, whichever applies.", "decimal"),
        "xfa:00006": ("Line 120. Capital deduction claimed for the year.", "decimal"),
        "xfa:00007": ("Amount 1A. Excess amount. Line 110 minus line 120, if negative, enter 0. Instance 1.", "decimal"),
        "xfa:00026": ("Line 130. Nova Scotia taxable capital in excess of capital deduction for the year. Amount 1A, 1C, or 1G, whichever applies. Instance 1.", "decimal"),
        "xfa:00028": ("Amount 2A. Line 130 multiplied by 4%.", "decimal"),
        "xfa:00032": ("Line 150. Nova Scotia financial institutions capital tax. Amount 2A or amount 2B, whichever applies.", "decimal"),
    }),
    ("fr", {
        "xfa:00004": ("Ligne 110. Capital pour l'année. Montant de la ligne 190 ou 290 de l'annexe 38, selon le cas.", "decimal"),
        "xfa:00006": ("Ligne 120. Abattement de capital demandé pour l'année.", "decimal"),
        "xfa:00007": ("Montant 1A. Montant excédent. Ligne 110 moins ligne 120, si négatif, inscrivez 0. Cas 1.", "decimal"),
        "xfa:00026": ("Ligne 130. Capital imposable de la Nouvelle-Écosse qui dépasse l'abattement de capital pour l'année. Montant 1A, 1C ou 1G, selon le cas. Cas 1.", "decimal"),
        "xfa:00028": ("Montant 2A. Ligne 130 multipliée par 4 pour cent.", "decimal"),
        "xfa:00032": ("Ligne 150. Impôt sur le capital des institutions financières de la Nouvelle-Écosse. Le montant 2A ou le montant 2B, selon le cas.", "decimal"),
    }),
):
    description = read_json(f"t2-s352-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, (label, value_type) in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["value_type_candidate"] == value_type, language
        assert candidate["dataset_status"] == "explicit_no_bind", language
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate", language
        assert candidate["review_status"] == "review_required", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, corporation in (("en", "Example Corporation"), ("fr", "Exemple Société")):
    check_fields(f"t2-s352-{language}-readback.json", language, {
        "xfa:00001": corporation, "xfa:00002": "123456789RC0001",
        "xfa:00004": "10000.00", "xfa:00006": "2500.00",
        "xfa:00007": "7500.00", "xfa:00026": "7500.00",
        "xfa:00028": "300.00", "xfa:00032": "300.00",
    })
for language, expected in (
    ("en", {
        "xfa:00001": ("Line 200. Name of each corporation that is a member of the related group. Row 1.", "text"),
        "xfa:00002": ("Line 300. Business Number. If a corporation is not registered, enter NR. Row 1.", "text"),
        "xfa:00003": ("Line 400. Allocation of basic capital deduction for the year. Row 1.", "decimal"),
        "xfa:00034": ("Line 200. Name of each corporation that is a member of the related group. Row 12.", "text"),
        "xfa:00035": ("Line 300. Business Number. If a corporation is not registered, enter NR. Row 12.", "text"),
        "xfa:00036": ("Line 400. Allocation of basic capital deduction for the year. Row 12.", "decimal"),
        "xfa:00037": ("Line 410. Total.", "decimal"),
    }),
    ("fr", {
        "xfa:00001": ("Ligne 200. Nom de chaque société membre du groupe lié. Rangée 1.", "text"),
        "xfa:00002": ("Ligne 300. Numéro d'entreprise. Si la société n'est pas enregistrée, inscrivez PE. Rangée 1.", "text"),
        "xfa:00003": ("Ligne 400. Répartition de l'abattement de capital de base pour l'année. Rangée 1.", "decimal"),
        "xfa:00034": ("Ligne 200. Nom de chaque société membre du groupe lié. Rangée 12.", "text"),
        "xfa:00035": ("Ligne 300. Numéro d'entreprise. Si la société n'est pas enregistrée, inscrivez PE. Rangée 12.", "text"),
        "xfa:00036": ("Ligne 400. Répartition de l'abattement de capital de base pour l'année. Rangée 12.", "decimal"),
        "xfa:00037": ("Ligne 410. Total.", "decimal"),
    }),
):
    description = read_json(f"t2-s353-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, (label, value_type) in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["value_type_candidate"] == value_type, language
        assert candidate["review_status"] == "review_required", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
        if value_type == "decimal":
            assert candidate["dataset_status"] == "explicit_no_bind", language
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate", language
for language, names in (("en", ("Example Financial Institution", "Second Financial Institution")),
                        ("fr", ("Institution financière exemple", "Deuxième institution financière"))):
    check_fields(f"t2-s353-{language}-readback.json", language, {
        "xfa:00001": names[0], "xfa:00002": "123456789RC0001",
        "xfa:00003": "6000000.00", "xfa:00034": names[1],
        "xfa:00035": "987654321RC0001", "xfa:00036": "4000000.00",
        "xfa:00037": "10000000.00",
    })
for language, expected in (
    ("en", {
        "xfa:00004": ("Line 106. Amount uppercase A. Total eligible expenditures for R&D made in the current year.", "decimal"),
        "xfa:00012": ("Line 700. Amount of New Brunswick R&D tax credit you originally calculated for the property you acquired, or the original user's tax credit where you acquired the property from a non-arm's-length party. Row 1.", "decimal"),
        "xfa:00026": ("Amount from column 700 or 710, whichever is less. Row 5.", "decimal"),
        "xfa:00057": ("Column K. Amount from column I or J, whichever is less. Row 5.", "decimal"),
        "xfa:00063": ("Amount Q. Total recapture of New Brunswick R&D tax credit (total of Amounts N, O, and P). Enter amount Q on line 573 of Schedule 5.", "decimal"),
    }),
    ("fr", {
        "xfa:00005": ("Ligne 106. Montant A majuscule. Dépenses admissibles totales pour la R&D faites dans l'année courante.", "decimal"),
        "xfa:00012": ("Ligne 700. Montant du crédit d'impôt du Nouveau-Brunswick pour la R&D calculé au départ à l'égard du bien que la société a acquis, ou du crédit d'impôt de l'utilisateur initial, si vous avez acquis le bien d'une personne avec lien de dépendance. Rangée 1.", "decimal"),
        "xfa:00025": ("Ligne 710. Montant calculé en utilisant le taux du crédit d'impôt du Nouveau-Brunswick pour la R&D à la date d'acquisition, ou à la date d'acquisition de l'utilisateur initial, sur le produit de disposition, si le bien a été vendu lors d'une transaction sans lien de dépendance, ou la juste valeur marchande, dans tous les autres cas. Rangée 5.", "decimal"),
        "xfa:00026": ("Le moins élevé des montants indiqués aux colonnes 700 ou 710. Rangée 5.", "decimal"),
        "xfa:00057": ("Colonne K. Le moins élevé des montants aux colonnes I ou J. Rangée 5.", "decimal"),
        "xfa:00063": ("Montant Q. Total de la récupération du crédit d'impôt du Nouveau-Brunswick pour la R&D. total des lignes N, O et P. (inscrivez le montant Q à la ligne 573 de l'annexe 5).", "decimal"),
    }),
):
    description = read_json(f"t2-s360-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, (label, value_type) in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["value_type_candidate"] == value_type, language
        assert candidate["dataset_status"] == "explicit_no_bind", language
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, corporation, business_number, date, line_a, line_b, line_d in (
    ("en", "Example Corporation", "123456789RC0001", "2025-12-31", "100000.00", "15000.00", "15000.00"),
    ("fr", "Exemple Société", "123456789RC0001", "2025-12-31", "100000.00", "15000.00", "15000.00"),
):
    check_fields(f"t2-s360-{language}-readback.json", language, {
        "xfa:00002": corporation,
        ("xfa:00011" if language == "en" else "xfa:00003"): business_number,
        ("xfa:00003" if language == "en" else "xfa:00004"): date,
        ("xfa:00004" if language == "en" else "xfa:00005"): line_a,
        ("xfa:00005" if language == "en" else "xfa:00006"): line_b,
        ("xfa:00010" if language == "en" else "xfa:00011"): line_d,
        "xfa:00012": "2000.00", "xfa:00013": "1500.00", "xfa:00014": "1500.00",
        "xfa:00024": "4000.00", "xfa:00025": "3000.00", "xfa:00026": "3000.00",
        "xfa:00057": "2500.00", "xfa:00058": "2500.00", "xfa:00063": "100.00",
    })
for language, corporation in (("en", "Example Corporation"), ("fr", "Société exemple")):
    description = read_json(f"t2-s366-{language}-description.json")["documents"][0]
    candidates = {item["candidate_id"]: item for item in description["field_candidates"]}
    expected = {
        "xfa:00001": "Corporation's name." if language == "en" else "Nom de la société.",
        "xfa:00002": "Business number. 9 digits, 2 letters, and 4 digits." if language == "en" else "Numéro d'entreprise. 9 chiffres, 2 lettres, et 4 chiffres.",
        "xfa:00012": "Amount 1F. Amount 1D multiplied by the result of amount 1E divided by 11,250." if language == "en" else "Montant 1F. Montant 1D multiplié par le résultat du montant 1E divisé par 11 250.",
        "xfa:00033": "Amount 2C. New Brunswick tax before credits. Amount 2A plus amount 2B." if language == "en" else "Montant 2C. Impôt du Nouveau-Brunswick avant les crédits. Montant 2A plus montant 2B.",
    }
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["widget_candidates"][0]["page_index"] == 0, language
        assert candidate["widget_candidates"][0]["display_bbox"], language
    check_fields(f"t2-s366-{language}-readback.json", language, {
        "xfa:00001": corporation, "xfa:00002": "123456789RC0001",
        "xfa:00003": "2025-12-31", "xfa:00005": "1000000.00",
        "xfa:00008": "120000.00", "xfa:00012": "64000.00",
        "xfa:00016": "64000.00", "xfa:00026": "90000.00",
        "xfa:00027": "910000.00", "xfa:00029": "2250.00",
        "xfa:00031": "127400.00", "xfa:00033": "129650.00",
    })
for language, corporation in (("en", "Example Corporation"), ("fr", "Société exemple")):
    description = read_json(f"t2-s367-{language}-description.json")["documents"][0]
    candidates = {item["candidate_id"]: item for item in description["field_candidates"]}
    expected = {
        "xfa:00005": "Line 100. Amount A. Total credit earned in the current tax year, total of all credit amounts from NB–SBITC–1 certificates received for the tax year, cannot exceed $75, 000." if language == "en" else "Ligne 100. Montant A. Total du crédit gagné dans l'année courante,montant total du crédit indiqué sur les certificats NB–SBITC–1 reçus pour l'année d'imposition, ne peut pas dépasser 75 000 $.",
        "xfa:00011": "Line 150. Amount lowercase c. Credit claimed in the current tax year. The least of amount C, $75,000 and New Brunswick income tax otherwise payable. Enter amount lower case c on line 578 of Schedule 5, Tax Calculation Supplementary – Corporations." if language == "en" else "Ligne 150. Montant c minuscule. Crédit demandé dans l'année d'imposition courante. Le moins élevé des montants suivants : montant C, 75 000 $ ou l'impôt sur le revenu du Nouveau-Brunswick autrement payable. Inscrivez le montant c minuscule à la ligne 578 de l'annexe 5, Calcul supplémentaire de l'impôt – Sociétés.",
        "xfa:00023": "Year of origin. 7th previous tax year ending on, Year 4 digits, Month 2 digits, Day 2 digits." if language == "en" else "Année d'origine. Septième année d'imposition précédente se terminant le : Année 4 chiffres, Mois 2 chiffres, Jour 2 chiffres.",
        "xfa:00039": "Total credit available for carryforward." if language == "en" else "Total du crédit disponible à reporter à une année suivante.",
    }
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["widget_candidates"][0]["display_bbox"], language
        assert candidate["widget_candidates"][0]["page_index"] == (1 if field_id in {"xfa:00023", "xfa:00039"} else 0), language
    check_fields(f"t2-s367-{language}-readback.json", language, {
        "xfa:00002": corporation, "xfa:00003": "123456789RC0001",
        "xfa:00004": "2025-12-31", "xfa:00005": "10000.00",
        "xfa:00011": "10000.00", "xfa:00016": "2024-12-31",
        "xfa:00022": "2500.00", "xfa:00023": "2018-12-31",
        "xfa:00024": "2000.00", "xfa:00037": "2025-12-31",
        "xfa:00039": "12000.00",
    })
for language, corporation in (("en", "Example Corporation"), ("fr", "Société exemple")):
    description = read_json(f"t2-s380-{language}-description.json")["documents"][0]
    candidates = {item["candidate_id"]: item for item in description["field_candidates"]}
    expected = {
        "xfa:00001": "Corporation's name." if language == "en" else "Nom de la société.",
        "xfa:00007": "Amount A. Summary of total eligible expenditures incurred in the current tax year. Line 109 plus line 117. Amount A cannot exceed the amount on line 107. Instance 1." if language == "en" else "Montant A. Sommaire des dépenses admissibles engagées dans l'année d'imposition courante. Ligne 109 plus ligne 117. Le montant A ne peut pas excéder le montant de la ligne 107. Cas 1.",
        "xfa:00028": "Line 150. Credit renounced." if language == "en" else "Ligne 150. Crédit ayant fait l'objet d'une renonciation.",
        "xfa:00037": "Line 200. Closing balance. Total credit available for carryforward. Amount E minus amount G." if language == "en" else "Ligne 200. Solde de fermeture. Total du crédit disponible à reporter aux années suivantes. Le montant E moins le montant G.",
        "xfa:00085": "Year of origin. Earliest year first. Year 4 digits, Month 2 digits, Day 2 digits. Row 20." if language == "en" else "Année d'origine. La plus récente d'abord. Année 4 chiffres, Mois 2 chiffres, Jour 2 chiffres. Rangée 20.",
        "xfa:00103": "Amount M. Refundable Manitoba R&D tax credit. Amount H, K, or L, whichever is the least. Enter on line 180 in Part 2." if language == "en" else "Montant M. Crédit d'impôt remboursable du Manitoba pour la R&D. Le montant le moins élevé des montants H, K, ou L. Inscrivez ce montant à la ligne 180 de la section 2.",
    }
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["widget_candidates"][0]["display_bbox"], language
        assert candidate["widget_candidates"][0]["page_index"] == (2 if field_id in {"xfa:00085", "xfa:00103"} else 0 if field_id in {"xfa:00001", "xfa:00007"} else 1), language
    check_fields(f"t2-s380-{language}-readback.json", language, {
        "xfa:00001": corporation, "xfa:00002": "123456789RC0001",
        "xfa:00003": "2025-12-31", "xfa:00004": "100000.00",
        "xfa:00007": "100000.00", "xfa:00028": "1000.00",
        "xfa:00037": "19000.00", "xfa:00040": "2024-12-31",
        "xfa:00046": "3000.00", "xfa:00047": "2006-12-31",
        "xfa:00085": "2025-12-31", "xfa:00087": "2500.00",
        "xfa:00096": "12750.00", "xfa:00103": "3000.00",
    })
for language, corporation in (("en", "Example Corporation"), ("fr", "Société exemple")):
    description = read_json(f"t2-s384-{language}-description.json")["documents"][0]
    candidates = {item["candidate_id"]: item for item in description["field_candidates"]}
    expected = {
        "xfa:00007": "Column A1. Line 150. Name of qualifying youth. Row 1." if language == "en" else "Colonne A1. Ligne 150. Nom de l'élève admissible. Rangée 1.",
        "xfa:00023": "Column A1. Line 150. Name of qualifying youth. Row 5." if language == "en" else "Colonne A1. Ligne 150. Nom de l'élève admissible. Rangée 5.",
        "xfa:00033": "Column A2. Line 250. Name of co-op student. Maximum 5 placements per co-op student. Row 1." if language == "en" else "Colonne A2. Ligne 250. Nom de l'élève inscrit à un programme d'enseignement coopératif. Maximum de 5 stages par élève inscrit. Rangée 1.",
        "xfa:00176": "Column A7. Line 650. Name of qualifying journeyperson. Qualifying periods of employment totalling up to 24 months. Row 5." if language == "en" else "Colonne A7. Ligne 650. Nom du compagnon admissible. Périodes d'emploi admissibles totalisant 24 mois maximum. Rangée 5.",
        "xfa:00190": "Amount H. Manitoba paid work experience tax credit. Total of amounts A to G. Enter amount H on line 622 of Schedule 5." if language == "en" else "Montant H. Crédit d'impôt du Manitoba pour l'expérience de travail rémunéré. Total des montants A à G. Inscrivez le montant H à la ligne 622 de l'annexe 5.",
    }
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["widget_candidates"][0]["display_bbox"], language
        assert candidate["widget_candidates"][0]["page_index"] == (3 if field_id in {"xfa:00176", "xfa:00190"} else 0 if field_id in {"xfa:00007", "xfa:00023"} else 1), language
    check_fields(f"t2-s384-{language}-readback.json", language, {
        "xfa:00002": corporation, "xfa:00003": "123456789RC0001",
        "xfa:00004": "2025-12-31", "xfa:00007": "Youth Example One" if language == "en" else "Jeune Exemple Un",
        "xfa:00023": "Youth Example Five" if language == "en" else "Jeune Exemple Cinq",
        "xfa:00028": "8750.00", "xfa:00033": "Co-op Student One" if language == "en" else "Étudiant coop Un",
        "xfa:00049": "Co-op Student Five" if language == "en" else "Étudiant coop Cinq",
        "xfa:00083": "Apprentice One" if language == "en" else "Apprenti Un",
        "xfa:00151": "High School Apprentice Five" if language == "en" else "Apprenti du secondaire Cinq",
        "xfa:00176": "Journeyperson Five" if language == "en" else "Compagnon Cinq",
        "xfa:00190": "29150.00",
    })
for language, corporation in (("en", "Example Corporation"), ("fr", "Société exemple")):
    description = read_json(f"t2-s383-{language}-description.json")["documents"][0]
    candidates = {item["candidate_id"]: item for item in description["field_candidates"]}
    expected = {
        "xfa:00001": "Corporation's name." if language == "en" else "Nom de la société.",
        "xfa:00015": "Amount 1F. Income eligible for Manitoba lower tax rate. Amount 1E multiplied by the result of taxable income for Manitoba divided by taxable income for all provinces." if language == "en" else "Montant 1F. Revenu admissible au taux d'imposition inférieur du Manitoba. Montant 1E multiplié par le résultat de revenu imposable pour le Manitoba divisé par revenu imposable pour toutes les provinces.",
        "xfa:00018": "Amount 2A. Manitoba tax at the higher rate. Amount 1G multiplied by 12%." if language == "en" else "Montant 2A. Impôt au taux supérieur du Manitoba. Montant 1G multiplié par 12 %.",
        "xfa:00021": "Amount 2C. Manitoba tax before credits. Amount 2A minus amount 2B." if language == "en" else "Montant 2C. Impôt du Manitoba avant les crédits. Montant 2A moins montant 2B.",
    }
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["widget_candidates"][0]["page_index"] == 0, language
        assert candidate["widget_candidates"][0]["display_bbox"], language
    check_fields(f"t2-s383-{language}-readback.json", language, {
        "xfa:00001": corporation, "xfa:00002": "123456789RC0001",
        "xfa:00003": "2025-12-31", "xfa:00005": "1000000.00",
        "xfa:00015": "180000.00", "xfa:00018": "98400.00",
        "xfa:00021": "98400.00",
    })
for language, corporation in (("en", "Example Corporation"), ("fr", "Exemple Société")):
    description = read_json(f"t2-s13-{language}-description.json")["documents"][0]
    candidates = {item["candidate_id"]: item for item in description["field_candidates"]}
    expected = {
        "xfa:00001": "Name of corporation." if language == "en" else "Nom de la société.",
        "xfa:00004": "Line 001. Description of property. Row 1." if language == "en" else "Ligne 001. Description du bien. Rangée 1.",
        "xfa:00024": "Line 001. Description of property. Row 6." if language == "en" else "Ligne 001. Description du bien. Rangée 6.",
        "xfa:00030": "Line 010. Balance at the end of the year. Total." if language == "en" else "Ligne 010. Solde à la fin de l'année. Total.",
        "xfa:00031": "Line 110. Balance at the beginning of the year. Reserve for doubtful debts." if language == "en" else "Ligne 110. Solde au début de l'année. Provision pour créances douteuses.",
    }
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["widget_candidates"][0]["page_index"] == 0, language
        assert candidate["widget_candidates"][0]["display_bbox"], language
    check_fields(f"t2-s13-{language}-readback.json", language, {
        "xfa:00001": corporation, "xfa:00002": "012345678RC0001",
        "xfa:00003": "2025-12-31", "xfa:00004": "Equipment reserve" if language == "en" else "Provision pour équipement",
        "xfa:00005": "1000.00", "xfa:00007": "750.00",
        "xfa:00024": "Other reserve" if language == "en" else "Autre provision",
        "xfa:00025": "400.00", "xfa:00027": "300.00",
        "xfa:00028": "1400.00", "xfa:00030": "1050.00",
        "xfa:00031": "200.00", "xfa:00033": "150.00",
    })
for language, corporation in (("en", "Example Corporation"), ("fr", "Exemple Société")):
    description = read_json(f"t2-s6-{language}-description.json")["documents"][0]
    candidates = {item["candidate_id"]: item for item in description["field_candidates"]}
    expected = {
        "xfa:00007": "Line 100. Column 1. Number of shares. Row 1." if language == "en" else "Ligne 100. Colonne 1. Nombre d'actions. Rangée 1.",
        "xfa:00010": "Line 110. Column 4. Date of acquisition. Year 4 digits. Month 2 digits. Day 2 digits. Row 1." if language == "en" else "Ligne 110. Colonne 4. Date d'acquisition. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres. Rangée 1.",
        "xfa:00014": "Line 150. Column 8. Gain or loss. Column 5 minus columns 6 and 7. Row 1." if language == "en" else "Ligne 150. Colonne 8. Gain ou perte. Colonne 5 moins colonnes 6 et 7. Rangée 1.",
        "xfa:00310": "Amount Q. Total capital losses. If amount P is negative, enter amount P. If amount P is positive, enter zero. Enter amount Q on line 210 of Schedule 4." if language == "en" else "Montant Q. Total des pertes en capital. Si le montant P est négatif, inscrivez le montant P. Si le montant P est positif, inscrivez zéro. Inscrivez le montant Q à la ligne 210 de l'annexe 4.",
        "xfa:00311": "Amount R. Taxable capital gains. If amount P is positive, enter the result of amount P multiplied by 50%; if amount P is negative, enter zero. Enter amount R on line 113 of Schedule 1." if language == "en" else "Montant R. Gains en capital imposables. Si le montant P est positif, inscrivez le résultat du montant P multiplié par 50 %. Si le montant P est négatif, inscrivez zéro. Inscrivez le montant R à la ligne 113 de l'annexe 1.",
    }
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["widget_candidates"][0]["page_index"] == (3 if field_id.startswith("xfa:003") else 0), language
        assert candidate["widget_candidates"][0]["display_bbox"], language
    assert all(candidates[field_id]["dataset_status"] == "explicit_no_bind"
               for field_id in ("xfa:00309", "xfa:00310", "xfa:00311")), language
    check_fields(f"t2-s6-{language}-readback.json", language, {
        "xfa:00001": corporation, "xfa:00002": "012345678RC0001",
        "xfa:00003": "2025-12-31", "xfa:00007": "10",
        "xfa:00008": "Example Holdings Ltd." if language == "en" else "Société Exemple Holdings",
        "xfa:00009": "Class A common" if language == "en" else "Actions ordinaires de catégorie A",
        "xfa:00010": "2024-02-29", "xfa:00011": "10000.00",
        "xfa:00012": "7000.00", "xfa:00013": "500.00",
        "xfa:00014": "2500.00", "xfa:00309": "2500.00",
        "xfa:00310": "0.00", "xfa:00311": "1250.00",
    })
for language, corporation in (("en", "Example Corporation"), ("fr", "Société exemple")):
    description = read_json(f"t2-s385-{language}-description.json")["documents"][0]
    candidates = {item["candidate_id"]: item for item in description["field_candidates"]}
    expected = {
        "xfa:00004": "Amount A. Credit at the end of the preceding taxation year." if language == "en" else "Montant A. Crédit disponible à la fin de l'année d'imposition précédente.",
        "xfa:00006": "Line 105. Credit at the beginning of the tax year, amount A minus line 104. Instance 1." if language == "en" else "Ligne 105. Crédit disponible au début de l'année d'imposition, montant A moins ligne 104. Cas 1.",
        "xfa:00012": "Line 200. Closing balance - credit available for carryforward, amount B minus line 160." if language == "en" else "Ligne 200. Solde de fermeture – crédit disponible pouvant être reporté à une année suivante, montant B moins ligne 160.",
        "xfa:00013": "Year of origin. 10th previous tax year ending on. Year 4 digits. Month 2 digits. Day 2 digits." if language == "en" else "Année d'origine. Dixième année d'imposition précédente se terminant le. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
        "xfa:00035": "Credit available for carryforward. Total, equals line 200." if language == "en" else "Crédit disponible pour report aux années suivantes. Total, est égal à la ligne 200.",
    }
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["widget_candidates"][0]["page_index"] == 0, language
        assert candidate["widget_candidates"][0]["display_bbox"], language
    assert candidates["xfa:00006"]["localization"]["description_method"] == (
        "xfa-assist-speak-v1" if language == "en"
        else "localized_line_prefix_over_xfa_label_v1"
    ), language
    check_fields(f"t2-s385-{language}-readback.json", language, {
        "xfa:00001": corporation, "xfa:00002": "123456789RC0001",
        "xfa:00003": "2025-12-31", "xfa:00004": "20000.00",
        "xfa:00006": "17000.00", "xfa:00011": "10000.00",
        "xfa:00012": "8000.00", "xfa:00013": "2015-12-31",
        "xfa:00014": "2000.00", "xfa:00033": "2025-12-31",
        "xfa:00034": "3000.00", "xfa:00035": "8000.00",
    })
for language, expected in (
    ("en", {"xfa:00005": "Name (row 1)",
             "xfa:00007": "Business number (see note 1) (row 1)",
             "xfa:00122": "Name (row 14)",
             "xfa:00130": "Book value of capital stock (row 14)"}),
    ("fr", {"xfa:00005": "Raison sociale (ligne 1)",
             "xfa:00007": "Numéro d'entreprise (lisez la remarque 1) (ligne 1)",
             "xfa:00122": "Raison sociale (ligne 14)",
             "xfa:00130": "Valeur aux livres du capital-actions (ligne 14)"}),
):
    description = read_json(f"t2-s9-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
for language, expected in (
    ("en", {"xfa:00005": "Name of recipient (please print) (row 1)",
             "xfa:00007": "Royalties (row 1)",
             "xfa:00089": "Name of recipient (please print) (row 13)",
             "xfa:00091": "Royalties (row 13)"}),
    ("fr", {"xfa:00005": "Nom du bénéficiaire (inscrire en lettres moulées) (ligne 1)",
             "xfa:00007": "Redevances (ligne 1)",
             "xfa:00089": "Nom du bénéficiaire (inscrire en lettres moulées) (ligne 13)",
             "xfa:00091": "Redevances (ligne 13)"}),
):
    description = read_json(f"t2-s14-{language}-description.json")["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label, language
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1", language
        assert candidate["widget_candidates"][0]["display_bbox"], language
check_fields("t2-s49-en-readback.json", "en", {
    "xfa:00007": "Example Associated Corporation",
    "xfa:00011": "Second Associated Corporation",
    "xfa:00010": "1234.56",
})
check_fields("t2-s49-fr-readback.json", "fr", {
    "xfa:00007": "Example Associated Corporation",
    "xfa:00011": "Second Associated Corporation",
    "xfa:00010": "1234.56",
})
check_fields("t2-s524-en-readback.json", "en", {
    "xfa:00002": "Example Corporation",
    "xfa:00003": "123456789RT0001",
})
check_fields("t2-s524-fr-readback.json", "fr", {
    "xfa:00002": "Société Exemple",
    "xfa:00003": "123456789RT0001",
})
for language in ("en", "fr"):
    result = read_json(f"t2-s524-{language}-readback.json")
    options = {field["printed_option_identifier_candidate"]: field
               for field in result["fields"]
               if field["printed_option_identifier_candidate"] is not None}
    assert len(options) == 21, (language, len(options))
    assert options["01"]["value_status"] == "unsupported", language
    for option, field in options.items():
        assert field["mapping_review_status"] == "review_required", (language, option)
        assert field["evidence"] and field["evidence"][0].get("bbox"), (language, option)
        if option == "01":
            continue
        assert field["value"] == "0" and field["value_status"] == "present", (language, option)
        assert field["value_source_method"] == "native_xfa_checkbox_appearance_v1", (language, option)
check_fields("t2-s525-en-readback.json", "en", {
    "xfa:00002": "Example Corporation",
    "xfa:00003": "123456789RT0001",
    "xfa:00005": "1234.56",
})
check_fields("t2-s525-fr-readback.json", "fr", {
    "xfa:00002": "Société Exemple",
    "xfa:00003": "123456789RT0001",
    "xfa:00005": "1234.56",
})
check_fields("t2-s49-reviewed-en-readback.json", "en", {
    "T2SCH49:T2SCH49-CRA-t2sch49-fill-26:line:495:0:decimal": "234.56",
    "T2SCH49:T2SCH49-CRA-t2sch49-fill-26:line:075:0:enum": "1",
})
check_fields("t2-s49-reviewed-fr-readback.json", "fr", {
    "T2SCH49:T2SCH49-CRA-t2sch49-fill-26:line:495:0:decimal": "234.56",
    "T2SCH49:T2SCH49-CRA-t2sch49-fill-26:line:075:0:enum": "1",
})
check_fields("t2-s432-en-readback.json", "en", {
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:field_key:business_number:0:identifier": "123456789RC0001",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:field_key:corporation_name:0:text": "Example Corporation",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:field_key:tax_year_end:0:date": "2025-12-31",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:100:0:text": "BC-CERT-0001",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:200:0:decimal": "1234.56",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:100:18:text": "BC-CERT-0019",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:200:18:decimal": "0.00",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:300:0:decimal": "1234.56",
})
check_fields("t2-s432-fr-readback.json", "fr", {
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:field_key:business_number:0:identifier": "123456789RC0001",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:field_key:corporation_name:0:text": "Exemple Société",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:field_key:tax_year_end:0:date": "2025-12-31",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:100:0:text": "BC-CERT-0001",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:200:0:decimal": "1234.56",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:100:18:text": "BC-CERT-0019",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:200:18:decimal": "0.00",
    "T2SCH432:T2SCH432-CRA-t2sch432-fill-22:line:300:0:decimal": "1234.56",
})
check_fields("t2-s16-en-readback.json", "en", {
    "xfa:00001": "Example Cooperative",
    "xfa:00002": "123456789RC0001",
    "xfa:00004": "1234.56",
})
check_fields("t2-s16-fr-readback.json", "fr", {
    "xfa:00001": "Example Cooperative",
    "xfa:00002": "123456789RC0001",
    "xfa:00004": "1234.56",
})
check_fields("t2-s301-en-readback.json", "en", {
    "xfa:00002": "Example Corporation",
    "xfa:00003": "123456789RC0001",
    "xfa:00005": "1234.56",
})
check_fields("t2-s301-fr-readback.json", "fr", {
    "xfa:00002": "Example Corporation",
    "xfa:00003": "123456789RC0001",
    "xfa:00005": "1234.56",
})
check_fields("t2-s444-en-readback.json", "en", {
    "xfa:00001": "Example Corporation",
    "xfa:00002": "123456789RC0001",
})
check_fields("t2-s444-fr-readback.json", "fr", {
    "xfa:00001": "Société Exemple",
    "xfa:00002": "123456789RC0001",
})
check_fields("t2-s502-en-readback.json", "en",
             read_request_values("specs/examples/t2sch502-generic-fill.en.json"))
check_fields("t2-s502-fr-readback.json", "fr",
             read_request_values("specs/examples/t2sch502-generic-fill.fr.json"))
check_fields("t5007-en-readback.json", "en", {
    "xfa:00004": "1234.56",
    "xfa:00005": "0.00",
})
check_fields("t5007-fr-readback.json", "fr", {
    "xfa:00004": "1234.56",
    "xfa:00005": "0.00",
})
check_fields("t5007-reviewed-en-readback.json", "en", {
    "T5007:T5007-2026:box:10:0:decimal": "1234.56",
    "T5007:T5007-2026:box:11:0:decimal": "0.00",
    "T5007:T5007-2026:box:12:0:identifier": "012345678",
    "T5007:T5007-2026:box:13:0:text": "R",
    "T5007:T5007-2026:field_key:recipient_first_name:0:text": "Avery",
    "T5007:T5007-2026:field_key:recipient_initials:0:text": "Q",
    "T5007:T5007-2026:field_key:recipient_last_name:0:text": "Example",
    "T5007:T5007-2026:field_key:recipient_address:0:text": "123 Example Rd, Ottawa ON",
    "T5007:T5007-2026:field_key:payer_name_address:0:text": "Example Agency, Ottawa ON",
    "T5007:T5007-2026:field_key:tax_year:0:year": "2025",
})
check_fields("t5007-reviewed-fr-readback.json", "fr", {
    "T5007:T5007-2026:box:10:0:decimal": "1234.56",
    "T5007:T5007-2026:box:11:0:decimal": "0.00",
    "T5007:T5007-2026:box:12:0:identifier": "012345678",
    "T5007:T5007-2026:box:13:0:text": "R",
    "T5007:T5007-2026:field_key:recipient_first_name:0:text": "Avery",
    "T5007:T5007-2026:field_key:recipient_initials:0:text": "Q",
    "T5007:T5007-2026:field_key:recipient_last_name:0:text": "Example",
    "T5007:T5007-2026:field_key:recipient_address:0:text": "123 Example Rd, Ottawa ON",
    "T5007:T5007-2026:field_key:payer_name_address:0:text": "Example Agency, Ottawa ON",
    "T5007:T5007-2026:field_key:tax_year:0:year": "2025",
})

for database_name in ("t1-en.sqlite", "t1-fr.sqlite", "t2201-en.sqlite", "t2201-fr.sqlite",
                      "t2202-en.sqlite", "t2202-fr.sqlite",
                      "t4-en.sqlite", "t4-fr.sqlite",
                      "t4e-en.sqlite", "t4e-fr.sqlite",
                      "t5008-en.sqlite", "t5008-fr.sqlite",
                      "t1-s3-en.sqlite", "t1-s3-fr.sqlite",
                      "t2-en.sqlite", "t2-fr.sqlite", "t2-s49-en.sqlite", "t2-s49-fr.sqlite",
                      "t2-s101-en.sqlite", "t2-s101-fr.sqlite",
                      "t2-s11-en.sqlite", "t2-s11-fr.sqlite",
                      "t2-s14-en.sqlite", "t2-s14-fr.sqlite",
                      "t2-s9-en.sqlite", "t2-s9-fr.sqlite",
                      "t2-s44-en.sqlite", "t2-s44-fr.sqlite",
                      "t2-s29-en.sqlite", "t2-s29-fr.sqlite",
                      "t2-s19-en.sqlite", "t2-s19-fr.sqlite",
                      "t2-s22-en.sqlite", "t2-s22-fr.sqlite",
                      "t2-s302-en.sqlite", "t2-s302-fr.sqlite",
                      "t2-s303-en.sqlite", "t2-s303-fr.sqlite",
                      "t2-s306-en.sqlite", "t2-s306-fr.sqlite",
                      "t2-s340-en.sqlite", "t2-s340-fr.sqlite",
                      "t2-s341-en.sqlite", "t2-s341-fr.sqlite",
                      "t2-s346-en.sqlite", "t2-s346-fr.sqlite",
                      "t2-s347-en.sqlite", "t2-s347-fr.sqlite",
                      "t2-s348-en.sqlite", "t2-s348-fr.sqlite",
                      "t2-s349-en.sqlite", "t2-s349-fr.sqlite",
                      "t2-s350-en.sqlite", "t2-s350-fr.sqlite",
                      "t2-s351-en.sqlite", "t2-s351-fr.sqlite",
                      "t2-s352-en.sqlite", "t2-s352-fr.sqlite",
                      "t2-s353-en.sqlite", "t2-s353-fr.sqlite",
                      "t2-s6-en.sqlite", "t2-s6-fr.sqlite",
                      "t2-s360-en.sqlite", "t2-s360-fr.sqlite",
                      "t2-s13-en.sqlite", "t2-s13-fr.sqlite",
                      "t2-s366-en.sqlite", "t2-s366-fr.sqlite",
                      "t2-s367-en.sqlite", "t2-s367-fr.sqlite",
                      "t2-s380-en.sqlite", "t2-s380-fr.sqlite",
                      "t2-s384-en.sqlite", "t2-s384-fr.sqlite",
                      "t2-s383-en.sqlite", "t2-s383-fr.sqlite",
                      "t2-s385-en.sqlite", "t2-s385-fr.sqlite",
                      "t2-s430-en.sqlite", "t2-s430-fr.sqlite",
                      "t2-s525-en.sqlite", "t2-s525-fr.sqlite",
                      "t2-s524-en.sqlite", "t2-s524-fr.sqlite",
                      "t2-s49-reviewed-en.sqlite", "t2-s49-reviewed-fr.sqlite",
                      "t2-s432-en.sqlite", "t2-s432-fr.sqlite",
                      "t2-s16-en.sqlite", "t2-s16-fr.sqlite",
                      "t2-s301-en.sqlite", "t2-s301-fr.sqlite",
                      "t2-s444-en.sqlite", "t2-s444-fr.sqlite",
                      "t2-s502-en.sqlite", "t2-s502-fr.sqlite",
                      "t5007-en.sqlite", "t5007-fr.sqlite",
                      "t5007-reviewed-en.sqlite", "t5007-reviewed-fr.sqlite"):
    with sqlite3.connect(run_dir / database_name) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", database_name
        assert db.execute("PRAGMA foreign_key_check").fetchall() == [], database_name

print("Bilingual T1, T2201, T2202, T3, T4, T4A, T4E, T4FHSA, T4RIF, T4RSP, T5, T5008, T1 Schedule 3, T2, T2 Schedules 6, 9, 11, 13, 14, 15, 16, 17, 19, 22, 29, 44, 49, 101, 301, 302, 303, 306, 340, 341, 346, 347, 348, 349, 350, 351, 352, 353, 360, 366, 367, 380, 383, 384, 385, 430, 444, 502, 524, 525, 432, and T5007 generic and reviewed fill/readback passed; values, descriptions, bounding boxes, and SQLite integrity verified.")
PY

printf 'Artifacts and machine-readable reports: %s\n' "$run_dir"
