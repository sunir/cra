"""Story: specs/story-t2-catalog-ingest.md — verified source acquisition."""

import hashlib
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from pathlib import Path
import subprocess

import pytest
import requests

from cra_forms.fetch import fetch_html, fetch_pdf


class _Response:
    def __init__(self, body):
        self.content = body

    def raise_for_status(self):
        return None



def test_fetch_persists_pdf_by_hash_and_reuses_unchanged_artifact(tmp_path, monkeypatch):
    body = b"%PDF-1.7\nfixture"
    expected = hashlib.sha256(body).hexdigest()
    calls = []

    def open_url(url, headers, timeout):
        calls.append(url)
        return _Response(body)

    monkeypatch.setattr("cra_forms.fetch.requests.get", open_url)
    path, digest = fetch_pdf("https://official.example/form.pdf", tmp_path, expected)
    same_path, same_digest = fetch_pdf("https://official.example/form.pdf", tmp_path, expected)

    assert path == tmp_path / f"{expected}.pdf"
    assert path.read_bytes() == body
    assert digest == same_digest == expected
    assert calls == ["https://official.example/form.pdf"]


def test_fetch_pdf_reuses_url_to_hash_cache_after_batch_restart(tmp_path, monkeypatch):
    body = b"%PDF-1.7\nfixture"
    calls = []

    def open_url(url, headers, timeout):
        calls.append(url)
        return _Response(body)

    monkeypatch.setattr("cra_forms.fetch.requests.get", open_url)
    first = fetch_pdf("https://official.example/form.pdf", tmp_path)
    second = fetch_pdf("https://official.example/form.pdf", tmp_path)
    assert first == second
    assert calls == ["https://official.example/form.pdf"]


def test_concurrent_same_url_fetches_use_distinct_atomic_temporary_files(tmp_path, monkeypatch):
    body = b"%PDF-1.7\nconcurrent fixture"
    barrier = Barrier(2)
    calls = []

    def open_url(url, headers, timeout):
        calls.append(url)
        barrier.wait(timeout=5)
        return _Response(body)

    monkeypatch.setattr("cra_forms.fetch.requests.get", open_url)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: fetch_pdf("https://official.example/form.pdf", tmp_path), range(2)))

    assert results[0] == results[1]
    assert results[0][0].read_bytes() == body
    assert len(calls) == 2
    assert not list(tmp_path.rglob("*.tmp"))


def test_fetch_rejects_non_pdf_without_leaving_an_artifact(tmp_path, monkeypatch):
    monkeypatch.setattr("cra_forms.fetch.requests.get", lambda url, **kwargs: _Response(b"not a pdf"))

    with pytest.raises(ValueError, match="PDF"):
        fetch_pdf("https://official.example/form.pdf", tmp_path)

    assert list(tmp_path.iterdir()) == []


def test_fetch_rejects_hash_mismatch_without_leaving_an_artifact(tmp_path, monkeypatch):
    monkeypatch.setattr("cra_forms.fetch.requests.get", lambda url, **kwargs: _Response(b"%PDF-1.7\nnew edition"))

    with pytest.raises(ValueError, match="SHA-256"):
        fetch_pdf("https://official.example/form.pdf", tmp_path, "0" * 64)

    assert list(tmp_path.iterdir()) == []


def test_fetch_falls_back_to_curl_after_requests_transport_failure(tmp_path, monkeypatch):
    body = b"%PDF-1.7\nofficial fixture"
    expected = hashlib.sha256(body).hexdigest()
    calls = []

    def request_failure(*args, **kwargs):
        raise requests.Timeout("read timed out")

    def curl_success(args, capture_output, timeout, check):
        calls.append(args)
        assert "--http1.1" in args
        assert "--proto-redir" in args
        assert "=https" in args
        assert timeout == 65
        Path(args[args.index("--output") + 1]).write_bytes(body)
        return subprocess.CompletedProcess(args, 0, stdout=b"", stderr=b"")

    monkeypatch.setattr("cra_forms.fetch.requests.get", request_failure)
    monkeypatch.setattr("cra_forms.fetch.shutil.which", lambda name: "/usr/bin/curl")
    monkeypatch.setattr("cra_forms.fetch.subprocess.run", curl_success)

    path, digest = fetch_pdf("https://official.example/form.pdf", tmp_path, expected)

    assert path.read_bytes() == body
    assert digest == expected
    assert len(calls) == 1
    assert list(tmp_path.iterdir()) == [path]


def test_fetch_reports_both_transport_errors_without_artifacts(tmp_path, monkeypatch):
    def request_failure(*args, **kwargs):
        raise requests.Timeout("read timed out")

    def curl_failure(args, capture_output, timeout, check):
        return subprocess.CompletedProcess(args, 28, stdout=b"", stderr=b"operation timed out")

    monkeypatch.setattr("cra_forms.fetch.requests.get", request_failure)
    monkeypatch.setattr("cra_forms.fetch.shutil.which", lambda name: "/usr/bin/curl")
    monkeypatch.setattr("cra_forms.fetch.subprocess.run", curl_failure)

    with pytest.raises(ValueError, match="requests.*curl.*operation timed out"):
        fetch_pdf("https://official.example/form.pdf", tmp_path)

    assert list(tmp_path.iterdir()) == []


def test_fetch_persists_hash_pinned_html_and_reuses_cache(tmp_path, monkeypatch):
    body = b"<!doctype html><html><body>official guide</body></html>"
    expected = hashlib.sha256(body).hexdigest()
    calls = []

    def open_url(url, headers, timeout):
        calls.append(url)
        return _Response(body)

    monkeypatch.setattr("cra_forms.fetch.requests.get", open_url)
    path, digest = fetch_html("https://official.example/guide.html", tmp_path, expected)
    same_path, same_digest = fetch_html("https://official.example/guide.html", tmp_path, expected)

    assert path == tmp_path / f"{expected}.html"
    assert same_path == path
    assert digest == same_digest == expected
    assert path.read_bytes() == body
    assert calls == ["https://official.example/guide.html"]


def test_fetch_html_rejects_non_html_and_hash_mismatch(tmp_path, monkeypatch):
    monkeypatch.setattr("cra_forms.fetch.requests.get", lambda url, **kwargs: _Response(b"not html"))
    with pytest.raises(ValueError, match="valid HTML page"):
        fetch_html("https://official.example/guide.html", tmp_path)
    assert list(tmp_path.iterdir()) == []

    body = b"<html>changed guide</html>"
    monkeypatch.setattr("cra_forms.fetch.requests.get", lambda url, **kwargs: _Response(body))
    with pytest.raises(ValueError, match="HTML page SHA-256"):
        fetch_html("https://official.example/guide.html", tmp_path, "0" * 64)
    assert list(tmp_path.iterdir()) == []
