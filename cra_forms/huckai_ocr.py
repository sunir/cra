"""Small, quiet client for the HuckAI OCR endpoint."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


OCR_ENDPOINT = "https://api.huckai.com/v1/ocr"
KEY_FILE = Path("/home/claude/.config/cra/ocr-api.key")
MAX_DOCUMENT_BYTES = 50_000_000
MAX_RESPONSE_BYTES = 50_000_000
REQUEST_TIMEOUT_SECONDS = 15
POLL_INTERVAL_SECONDS = 2
MAX_POLLS = 120
FORMATS = {"json", "html", "markdown", "text"}
JOB_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")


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
    try:
        parsed = urlsplit(endpoint)
        return (
            parsed.scheme == "http"
            and parsed.hostname in {"127.0.0.1", "::1", "localhost"}
            and parsed.port is not None
            and parsed.path == "/v1/ocr"
            and not parsed.username
            and not parsed.password
            and not parsed.query
            and not parsed.fragment
        )
    except ValueError:
        return False


def _multipart_body(
    document: bytes,
    fmt: str,
    keep_header_footer: bool,
    media_type: str,
    filename: str,
) -> tuple[bytes, str]:
    boundary = "cra-" + secrets.token_hex(16)
    chunks = [
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
        f"Content-Type: {media_type}\r\n\r\n".encode("ascii"),
        document,
        b"\r\n",
    ]
    fields = [("format", fmt)]
    if keep_header_footer:
        fields.append(("keep_header_footer", "true"))
    for name, value in fields:
        chunks.extend([
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n".encode("ascii"),
            value.encode("ascii"),
            b"\r\n",
        ])
    chunks.append(f"--{boundary}--\r\n".encode("ascii"))
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def _api_request(
    url: str,
    method: str,
    key: bytes,
    *,
    body: bytes | None = None,
    content_type: str | None = None,
    timeout: int,
) -> tuple[int, bytes]:
    headers = {"X-Api-Key": key.decode("ascii"), "Accept": "*/*"}
    if content_type:
        headers["Content-Type"] = content_type
    request = Request(url, data=body, headers=headers, method=method)
    opener = build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            response_body = response.read(MAX_RESPONSE_BYTES + 1)
            status = response.status
    except HTTPError as exc:
        try:
            error_body = exc.read(MAX_RESPONSE_BYTES + 1)
        except Exception:
            error_body = b""
        finally:
            exc.close()
        code, message = _api_error_details(error_body, key)
        raise OCRRequestError(f"OCR service returned HTTP {exc.code}; {code}: {message}") from None
    except (URLError, TimeoutError, OSError):
        raise OCRRequestError("OCR request failed before a response was received") from None
    except Exception:
        # Never expose exception reprs: transport exceptions can retain Request headers.
        raise OCRRequestError("OCR request failed before a response was received") from None

    if len(response_body) > MAX_RESPONSE_BYTES:
        raise OCRRequestError("OCR response exceeds the 50 MB limit")
    if key in response_body:
        raise OCRRequestError("OCR response contained the API credential; response discarded")
    return status, response_body


def _api_error_details(body: bytes, key: bytes) -> tuple[str, str]:
    """Extract safe error fields without reflecting credentials or headers."""
    try:
        payload = json.loads(body[:MAX_RESPONSE_BYTES])
        error = payload.get("error", {}) if isinstance(payload, dict) else {}
        if not isinstance(error, dict):
            error = {}
    except (json.JSONDecodeError, UnicodeDecodeError, TypeError):
        error = {}

    raw_code = error.get("code")
    code = raw_code if isinstance(raw_code, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,63}", raw_code) else "api_error"
    raw_message = error.get("message")
    if not isinstance(raw_message, str):
        return code, "No structured API error message"

    # Never repeat header names or bearer-shaped text supplied by a response.
    if re.search(r"(?i)\b(?:x-api-key|authorization|x-client-id)\b", raw_message):
        return code, "API message omitted because it contained header-like text"
    message = raw_message.replace(key.decode("ascii"), "[redacted]")
    message = re.sub(r"(?i)\bbearer\s+\S+", "[redacted credential]", message)
    message = " ".join("".join(ch if ch.isprintable() else " " for ch in message).split())
    return code, message[:400] or "No structured API error message"


def ocr_file(
    file_path: str | Path,
    *,
    key_file: str | Path = KEY_FILE,
    endpoint: str = OCR_ENDPOINT,
    timeout: int = REQUEST_TIMEOUT_SECONDS,
    format: str = "json",
    keep_header_footer: bool = False,
    poll_interval_seconds: float = POLL_INTERVAL_SECONDS,
    max_polls: int = MAX_POLLS,
) -> bytes:
    """Submit a PDF, PNG, or JPEG and return its OCR result asynchronously.

    Uploads use multipart fields ``file`` and ``format``. The client polls the
    job at a bounded interval, downloads the result, then deletes the job.
    Redirects are refused so credentials cannot be forwarded to another host.
    No request headers or key values are logged or included in errors.
    """
    if not _endpoint_is_allowed(endpoint):
        raise OCRRequestError("OCR endpoint must be the configured HTTPS service")
    if format not in FORMATS:
        raise OCRRequestError("OCR format must be json, html, markdown, or text")
    if keep_header_footer and format not in {"html", "markdown"}:
        raise OCRRequestError("keep_header_footer is supported only for html or markdown")
    if not 1 <= max_polls <= MAX_POLLS or poll_interval_seconds < 0 or timeout <= 0:
        raise OCRRequestError("OCR polling limits are invalid")
    path = Path(file_path)
    try:
        document = path.read_bytes()
    except OSError as exc:
        raise OCRRequestError("PDF input could not be read") from exc
    if len(document) > MAX_DOCUMENT_BYTES:
        raise OCRRequestError("PDF input exceeds the 50 MB limit")
    if document.startswith(b"%PDF-"):
        media_type, filename = "application/pdf", "scan.pdf"
    elif document.startswith(b"\x89PNG\r\n\x1a\n"):
        media_type, filename = "image/png", "scan.png"
    elif document.startswith(b"\xff\xd8\xff"):
        media_type, filename = "image/jpeg", "scan.jpg"
    else:
        raise OCRRequestError("Input is not a PDF, PNG, or JPEG")

    key = _read_key(Path(key_file))
    upload, multipart_type = _multipart_body(document, format, keep_header_footer, media_type, filename)
    base_url = endpoint.removesuffix("/v1/ocr")
    job_id = None
    try:
        status, accepted = _api_request(
            endpoint, "POST", key, body=upload, content_type=multipart_type, timeout=timeout,
        )
        if status != 202:
            raise OCRRequestError(f"OCR submission returned unexpected HTTP {status}")
        try:
            accepted_json = json.loads(accepted)
            job_id = accepted_json["job_id"]
            accepted_state = accepted_json["status"]
        except (json.JSONDecodeError, KeyError, TypeError):
            raise OCRRequestError("OCR service returned an invalid job receipt") from None
        if accepted_state != "queued":
            raise OCRRequestError("OCR service returned an unexpected submission state")
        if not isinstance(job_id, str) or not JOB_ID_PATTERN.fullmatch(job_id):
            job_id = None
            raise OCRRequestError("OCR service returned an invalid job identifier")

        job_url = f"{base_url}/v1/jobs/{job_id}"
        result = None
        for attempt in range(max_polls):
            if attempt:
                time.sleep(poll_interval_seconds)
            poll_status, poll_body = _api_request(job_url, "GET", key, timeout=timeout)
            if poll_status != 200:
                raise OCRRequestError(f"OCR job polling returned HTTP {poll_status}")
            try:
                job = json.loads(poll_body)
                state = job["status"]
            except (json.JSONDecodeError, KeyError, TypeError):
                raise OCRRequestError("OCR service returned an invalid job status") from None
            if state == "done":
                result_status, result = _api_request(job_url + "/result", "GET", key, timeout=timeout)
                if result_status != 200:
                    raise OCRRequestError(f"OCR result retrieval returned HTTP {result_status}")
                break
            if state == "failed":
                safe_code, safe_message = _api_error_details(json.dumps({"error": job.get("error", {})}).encode(), key)
                raise OCRRequestError(f"OCR job failed with HTTP {poll_status}; {safe_code}: {safe_message}")
            if state not in {"queued", "running"}:
                raise OCRRequestError("OCR service returned an unknown job status")
        else:
            raise OCRRequestError("OCR job exceeded the polling limit")

        delete_status, _ = _api_request(job_url, "DELETE", key, timeout=timeout)
        if delete_status != 204:
            raise OCRRequestError("OCR result received, but job cleanup failed")
        job_id = None
        assert result is not None
        return result
    except Exception:
        if job_id is not None:
            try:
                _api_request(f"{base_url}/v1/jobs/{job_id}", "DELETE", key, timeout=timeout)
            except Exception:
                pass
        raise


def ocr_pdf(pdf_path: str | Path, **kwargs) -> bytes:
    """Backward-compatible PDF-only entry point."""
    try:
        header = Path(pdf_path).read_bytes()[:5]
    except OSError as exc:
        raise OCRRequestError("PDF input could not be read") from exc
    if header != b"%PDF-":
        raise OCRRequestError("Input is not a PDF")
    return ocr_file(pdf_path, **kwargs)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Send a local PDF, PNG, or JPEG to HuckAI OCR.")
    parser.add_argument("file", type=Path, help="PDF, PNG, or JPEG to OCR")
    parser.add_argument("--output", type=Path, help="write response bytes to this file (default: stdout)")
    parser.add_argument("--format", choices=sorted(FORMATS), default="json")
    parser.add_argument("--keep-header-footer", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = ocr_file(args.file, format=args.format, keep_header_footer=args.keep_header_footer)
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
