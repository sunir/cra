# HuckAI OCR client

`cra-huckai-ocr` sends a local PDF, PNG, or JPEG to `https://api.huckai.com/v1/ocr` as a
`multipart/form-data` upload with fields `file` and `format`. The API returns a
queued job ID; the client polls for completion, fetches the result, and deletes
the job. It reads the API credential from
`/home/claude/.config/cra/ocr-api.key`; the file must be owned by the running
user with mode `600`, and its parent directory must be owned by that user with
mode `700`. The key is not accepted as a command-line argument or environment
variable.

Run it as the `claude` user after Sunir carries the key to the approved path:

```sh
uv run cra-huckai-ocr scanned-page.png --output scanned-page.ocr.json
```

The public gateway receives only `X-Api-Key`; it maps that client credential to
the upstream `Authorization` and `X-Client-Id` headers. The CRA client never
sends those upstream headers. It does not log request headers or include them
in errors, refuses redirects, and discards a response that contains the
credential. Polling is limited to 120 requests, two seconds apart by default.
No retry is made for submission or transport errors.

For HTTP API errors, the CLI prints the status, stable API error code, and a
sanitized message. It omits header-like messages and redacts the key if a
service error reflects it.

The isolated fake-endpoint tests verify multipart fields, the asynchronous
submit/poll/result/delete sequence, bounded polling, required headers,
permission checks, quiet logging, and credential-echo rejection:

```sh
uv run pytest -q tests/test_huckai_ocr.py
```

No request has been made to the live endpoint. The fake tests use only a
temporary synthetic credential and do not require the approved key file. No
key has been created or copied by this client.
