"""Small, quiet client for the HuckAI OCR endpoint."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import stat
import sys
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


OCR_ENDPOINT = "https://api.huckai.com/v1/ocr"
CLIENT_ID = "cra"
KEY_FILE = Path("/home/claude/.config/cra/ocr-api.key")
MAX_DOCUMENT_BYTES = 50_000_000
MAX_RESPONSE_BYTES = 50_000_000
REQUEST_TIMEOUT_SECONDS = 120


class OCRRequestError(RuntimeError):
    """A sanitized OCR request failure; never includes request headers."""


class _NoRedirect(HTTPRedirectHandler):
    """Do not forward a credential-bearing request to a redirect target."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        return None


def _read_key(key_file: Path) -> bytes:
    """Read a private one-line key only from the approved owner/mode."""
    try:
        parent = key_file.parent.stat()
        file_stat = key_file.lstat()
    except OSError as exc:
        raise OCRRequestError("OCR API key file is unavailable") from exc

    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or stat.S_IMODE(parent.st_mode) != 0o700:
        raise OCRRequestError("OCR API key directory must be owned by this user with mode 700")
    if not stat.S_ISREG(file_stat.st_mode) or file_stat.st_uid != os.getuid() or stat.S_IMODE(file_stat.st_mode) != 0o600:
        raise OCRRequestError("OCR API key file must be a regular file owned by this user with mode 600")

    try:
        key = key_file.read_bytes().strip()
    except OSError as exc:
        raise OCRRequestError("OCR API key file could not be read") from exc
    if not key or any(byte < 0x21 or byte > 0x7e for byte in key):
        raise OCRRequestError("OCR API key file must contain one non-empty line")
    return key


def _endpoint_is_allowed(endpoint: str) -> bool:
    if endpoint == OCR_ENDPOINT:
        return True
    # Permit only loopback HTTP endpoints for isolated local integration tests.
    return endpoint.startswith(("http://127.0.0.1:", "http://[::1]:", "http://localhost:"))


def ocr_pdf(
    pdf_path: str | Path,
    *,
    key_file: str | Path = KEY_FILE,
    endpoint: str = OCR_ENDPOINT,
    timeout: int = REQUEST_TIMEOUT_SECONDS,
) -> bytes:
    """POST raw PDF bytes and return the OCR response body.

    The production request uses HTTPS, raw ``application/pdf`` bytes, and the
    Authorization and X-Client-Id headers. Redirects are refused so the key
    cannot be forwarded to another host. No request headers or key values are
    logged or included in errors.
    """
    if not _endpoint_is_allowed(endpoint):
        raise OCRRequestError("OCR endpoint must be the configured HTTPS service")
    path = Path(pdf_path)
    try:
        document = path.read_bytes()
    except OSError as exc:
        raise OCRRequestError("PDF input could not be read") from exc
    if len(document) > MAX_DOCUMENT_BYTES:
        raise OCRRequestError("PDF input exceeds the 50 MB limit")
    if not document.startswith(b"%PDF-"):
        raise OCRRequestError("Input is not a PDF")

    key = _read_key(Path(key_file))
    try:
        key_text = key.decode("ascii")
    except UnicodeDecodeError:
        raise OCRRequestError("OCR API key must be ASCII text") from None
    request = Request(
        endpoint,
        data=document,
        headers={
            "Authorization": "Bearer " + key_text,
            "X-Client-Id": CLIENT_ID,
            "Content-Type": "application/pdf",
            "Accept": "application/json",
        },
        method="POST",
    )
    opener = build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            if response.status < 200 or response.status >= 300:
                raise OCRRequestError(f"OCR service returned HTTP {response.status}")
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise OCRRequestError("OCR response exceeds the 50 MB limit")
    except HTTPError as exc:
        # Do not render exception/request objects: they may contain headers.
        raise OCRRequestError(f"OCR service returned HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError):
        raise OCRRequestError("OCR request failed before a response was received") from None
    except Exception:
        raise OCRRequestError("OCR request failed before a response was received") from None

    if key in body:
        raise OCRRequestError("OCR response contained the API credential; response discarded")
    return body


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Send a local PDF to HuckAI OCR.")
    parser.add_argument("pdf", type=Path, help="PDF to OCR")
    parser.add_argument("--output", type=Path, help="write response bytes to this file (default: stdout)")
    args = parser.parse_args(argv)
    try:
        result = ocr_pdf(args.pdf)
        if args.output:
            args.output.write_bytes(result)
        else:
            sys.stdout.buffer.write(result)
            sys.stdout.buffer.write(b"\n")
    except OCRRequestError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except OSError:
        print("OCR response could not be written", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
