"""Fetch immutable, hash-addressed PDF source artifacts."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import requests

_MAX_PDF_BYTES = 50_000_000


def _curl_download(source_url: str) -> bytes:
    """Use curl as a transport fallback for official hosts that stall requests."""
    executable = shutil.which("curl")
    if executable is None:
        raise ValueError("curl is unavailable for the HTTPS transport fallback")
    with tempfile.NamedTemporaryFile(prefix="cra-form-fetch-", suffix=".pdf", delete=False) as output:
        temporary = Path(output.name)
    try:
        result = subprocess.run(
            [
                executable,
                "--silent",
                "--show-error",
                "--fail",
                "--location",
                "--http1.1",
                "--proto",
                "=https",
                "--proto-redir",
                "=https",
                "--connect-timeout",
                "10",
                "--max-time",
                "60",
                "--retry",
                "1",
                "--retry-delay",
                "1",
                "--max-filesize",
                str(_MAX_PDF_BYTES),
                "--output",
                str(temporary),
                source_url,
            ],
            capture_output=True,
            timeout=65,
            check=False,
        )
        if result.returncode:
            detail = result.stderr.decode("utf-8", errors="replace").strip()
            raise ValueError(detail or f"curl exited with status {result.returncode}")
        return temporary.read_bytes()
    except subprocess.TimeoutExpired as exc:
        raise ValueError("curl transport exceeded its 65 second limit") from exc
    finally:
        temporary.unlink(missing_ok=True)


def _download_body(source_url: str) -> bytes:
    if not source_url.startswith("https://"):
        raise ValueError("source URL must use HTTPS")
    try:
        response = requests.get(
            source_url,
            headers={"User-Agent": "cra-form-pipeline/0.1"},
            timeout=(10, 12),
        )
        response.raise_for_status()
        body = response.content
    except requests.HTTPError as exc:
        raise ValueError(f"could not fetch official source: {exc}") from exc
    except requests.RequestException as request_exc:
        try:
            body = _curl_download(source_url)
        except ValueError as curl_exc:
            raise ValueError(
                f"could not fetch official source with requests ({request_exc}) "
                f"or curl ({curl_exc})"
            ) from request_exc
    if len(body) > _MAX_PDF_BYTES:
        raise ValueError("source exceeds the 50 MB artifact limit")
    return body


def _fetch_source(
    source_url: str,
    artifact_dir: Path | str,
    expected_sha256: str | None,
    suffix: str,
    content_check,
    media_label: str,
) -> tuple[Path, str]:
    if not source_url.startswith("https://"):
        raise ValueError("source URL must use HTTPS")
    if expected_sha256 is not None and (len(expected_sha256) != 64 or any(c not in "0123456789abcdef" for c in expected_sha256)):
        raise ValueError("expected SHA-256 must be 64 lowercase hexadecimal characters")
    artifact_dir = Path(artifact_dir)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    if expected_sha256:
        cached = artifact_dir / f"{expected_sha256}{suffix}"
        if cached.is_file():
            body = cached.read_bytes()
            if content_check(body) and hashlib.sha256(body).hexdigest() == expected_sha256:
                return cached, expected_sha256
            cached.unlink()
    body = _download_body(source_url)
    if not content_check(body):
        raise ValueError(f"source response is not a valid {media_label}")
    digest = hashlib.sha256(body).hexdigest()
    if expected_sha256 and digest != expected_sha256:
        raise ValueError(f"downloaded {media_label} SHA-256 does not match manifest")
    destination = artifact_dir / f"{digest}{suffix}"
    with tempfile.NamedTemporaryFile(
        prefix=f".{digest}.{os.getpid()}.", suffix=".tmp", dir=artifact_dir, delete=False,
    ) as temporary_file:
        temporary = Path(temporary_file.name)
    try:
        temporary.write_bytes(body)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination, digest


def fetch_pdf(source_url: str, artifact_dir: Path | str, expected_sha256: str | None = None) -> tuple[Path, str]:
    root = Path(artifact_dir)
    url_cache = root / ".url-cache" / f"{hashlib.sha256(source_url.encode('utf-8')).hexdigest()}.json"
    if expected_sha256 is None:
        try:
            record = json.loads(url_cache.read_text(encoding="utf-8"))
            cached_digest = record.get("sha256")
            cached_pdf = root / f"{cached_digest}.pdf"
            if record.get("source_url") == source_url and isinstance(cached_digest, str):
                if cached_pdf.is_file() and hashlib.sha256(cached_pdf.read_bytes()).hexdigest() == cached_digest:
                    return cached_pdf, cached_digest
        except (OSError, json.JSONDecodeError, AttributeError):
            pass
    result = _fetch_source(
        source_url,
        artifact_dir,
        expected_sha256,
        ".pdf",
        lambda body: body.startswith(b"%PDF-"),
        "PDF",
    )
    if expected_sha256 is None:
        cached_path, digest = result
        url_cache.parent.mkdir(parents=True, exist_ok=True)
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", prefix=f".{url_cache.name}.{os.getpid()}.",
                suffix=".tmp", dir=url_cache.parent, delete=False,
            ) as temporary_file:
                temporary = Path(temporary_file.name)
                temporary_file.write(json.dumps({"source_url": source_url, "sha256": digest}, sort_keys=True) + "\n")
            os.replace(temporary, url_cache)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    return result


def fetch_html(source_url: str, artifact_dir: Path | str, expected_sha256: str | None = None) -> tuple[Path, str]:
    def is_html(body: bytes) -> bool:
        prefix = body.lstrip(b"\xef\xbb\xbf\t\r\n ").lower()
        return prefix.startswith((b"<!doctype html", b"<html"))

    return _fetch_source(source_url, artifact_dir, expected_sha256, ".html", is_html, "HTML page")
