# HuckAI OCR client

`cra-huckai-ocr` sends a local PDF to `https://api.huckai.com/v1/ocr` as raw
`application/pdf` bytes. It reads the bearer credential from
`/home/claude/.config/cra/ocr-api.key`; the file must be owned by the running
user with mode `600`, and its parent directory must be owned by that user with
mode `700`. The key is not accepted as a command-line argument or environment
variable.

Run it as the `claude` user after Sunir carries the key to the approved path:

```sh
uv run cra-huckai-ocr scanned-page.pdf --output scanned-page.ocr.json
```

The client sends `Authorization: Bearer …` and `X-Client-Id: cra`. It does not
log request headers or include them in errors, refuses redirects, and discards
a response that contains the credential. It has no network retry or real API
call built into its test path.

The isolated fake-endpoint test verifies the method, path, PDF bytes, headers,
permission checks, quiet logging, and credential-echo rejection:

```sh
uv run pytest -q tests/test_huckai_ocr.py
```

The request-body format is currently raw PDF bytes. The fake test does not
establish that the live endpoint accepts this format; Flow should confirm that
during the real endpoint check. No key has been created or copied by this
client.
