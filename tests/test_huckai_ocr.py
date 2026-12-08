import json
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

import cra_forms.huckai_ocr as huckai_ocr
from cra_forms.huckai_ocr import OCRRequestError, ocr_file, ocr_pdf


def _private_key_file(tmp_path, value="fake-test-credential"):
    config = tmp_path / "config"
    config.mkdir(mode=0o700)
    config.chmod(0o700)
    key_file = config / "ocr-api.key"
    key_file.write_text(value + "\n", encoding="utf-8")
    key_file.chmod(0o600)
    return key_file


def _fields(content_type, body):
    message = BytesParser(policy=policy.default).parsebytes(
        f"MIME-Version: 1.0\r\nContent-Type: {content_type}\r\n\r\n".encode() + body
    )
    if not message.is_multipart():
        return {}
    fields = {}
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        fields[name] = part.get_payload(decode=True)
    return fields


def _fake_endpoint(*, finish_after=2, result_body=b'{"text":"sample OCR result"}'):
    state = {"requests": [], "polls": 0, "finish_after": finish_after, "result_body": result_body}

    class Handler(BaseHTTPRequestHandler):
        def _body(self):
            return self.rfile.read(int(self.headers.get("Content-Length", "0")))

        def _record(self, body=b""):
            state["requests"].append((self.command, self.path, dict(self.headers), body))

        def _public_auth_ok(self):
            return (
                self.headers.get("X-Api-Key") == "fake-test-credential"
                and "Authorization" not in self.headers
                and "X-Client-Id" not in self.headers
            )

        def _json(self, status, payload):
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):  # noqa: N802
            body = self._body()
            self._record(body)
            if not self._public_auth_ok():
                self._json(401, {"error": {
                    "code": "unauthorized",
                    "message": f"client credential {self.headers.get('X-Api-Key', '')} rejected",
                }})
                return
            content_type = self.headers.get("Content-Type", "")
            fields = _fields(content_type, body)
            if not content_type.startswith("multipart/form-data;") or "file" not in fields:
                self._json(400, {"error": {"code": "bad_request", "message": "multipart required"}})
                return
            self._json(202, {"job_id": "0123456789abcdef0123456789abcdef", "status": "queued", "status_url": "/v1/jobs/0123456789abcdef0123456789abcdef"})

        def do_GET(self):  # noqa: N802
            self._record()
            if not self._public_auth_ok():
                self._json(401, {"error": {"code": "unauthorized", "message": "public key required"}})
                return
            job = "/v1/jobs/0123456789abcdef0123456789abcdef"
            if self.path == job:
                state["polls"] += 1
                status = "done" if state["polls"] >= state["finish_after"] else "running"
                self._json(200, {"job_id": "0123456789abcdef0123456789abcdef", "status": status})
            elif self.path == job + "/result":
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(state["result_body"])))
                self.end_headers()
                self.wfile.write(state["result_body"])
            else:
                self._json(404, {"error": {"code": "not_found", "message": "no such path"}})

        def do_DELETE(self):  # noqa: N802
            self._record()
            if not self._public_auth_ok():
                self._json(401, {"error": {"code": "unauthorized", "message": "public key required"}})
                return
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, format, *args):  # noqa: A002
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, state, f"http://127.0.0.1:{server.server_port}/v1/ocr"


def test_ocr_pdf_uses_multipart_async_job_contract_and_deletes_job(tmp_path, caplog):
    server, thread, state, endpoint = _fake_endpoint()
    try:
        pdf = tmp_path / "scan.pdf"
        source_bytes = b"%PDF-1.7\nfixture scanned page\n%%EOF"
        pdf.write_bytes(source_bytes)

        result = ocr_pdf(
            pdf,
            key_file=_private_key_file(tmp_path),
            endpoint=endpoint,
            poll_interval_seconds=0,
            max_polls=3,
            timeout=3,
            format="text",
        )

        assert result == b'{"text":"sample OCR result"}'
        assert state["polls"] == 2
        requests = state["requests"]
        assert [item[:2] for item in requests] == [
            ("POST", "/v1/ocr"),
            ("GET", "/v1/jobs/0123456789abcdef0123456789abcdef"),
            ("GET", "/v1/jobs/0123456789abcdef0123456789abcdef"),
            ("GET", "/v1/jobs/0123456789abcdef0123456789abcdef/result"),
            ("DELETE", "/v1/jobs/0123456789abcdef0123456789abcdef"),
        ]
        method, _, headers, body = requests[0]
        assert method == "POST"
        assert headers["X-Api-Key"] == "fake-test-credential"
        assert "Authorization" not in headers
        assert "X-Client-Id" not in headers
        assert headers["Content-Type"].startswith("multipart/form-data; boundary=")
        assert headers["Content-Type"] != "application/pdf"
        fields = _fields(headers["Content-Type"], body)
        assert fields == {"file": source_bytes, "format": b"text"}
        assert all(item[2]["X-Api-Key"] == "fake-test-credential" for item in requests)
        assert all("Authorization" not in item[2] and "X-Client-Id" not in item[2] for item in requests)
        assert "fake-test-credential" not in caplog.text
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_ocr_image_uses_public_key_and_multipart_image_contract(tmp_path):
    server, thread, state, endpoint = _fake_endpoint()
    try:
        image = tmp_path / "synthetic.png"
        image_bytes = b"\x89PNG\r\n\x1a\nsynthetic-test-page"
        image.write_bytes(image_bytes)

        result = ocr_file(
            image,
            key_file=_private_key_file(tmp_path),
            endpoint=endpoint,
            poll_interval_seconds=0,
            timeout=3,
            format="json",
        )

        assert result == b'{"text":"sample OCR result"}'
        method, path, headers, body = state["requests"][0]
        assert method == "POST" and path == "/v1/ocr"
        assert headers["X-Api-Key"] == "fake-test-credential"
        assert "Authorization" not in headers
        assert "X-Client-Id" not in headers
        assert b"Content-Type: image/png" in body
        assert image_bytes in body
        assert state["requests"][-1][:2] == ("DELETE", "/v1/jobs/0123456789abcdef0123456789abcdef")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_ocr_pdf_stops_after_bounded_polling_and_deletes_job(tmp_path):
    server, thread, state, endpoint = _fake_endpoint(finish_after=999)
    try:
        pdf = tmp_path / "scan.pdf"
        pdf.write_bytes(b"%PDF-1.7\nfixture")
        with pytest.raises(OCRRequestError, match="polling limit"):
            ocr_pdf(
                pdf,
                key_file=_private_key_file(tmp_path),
                endpoint=endpoint,
                poll_interval_seconds=0,
                max_polls=2,
                timeout=3,
            )
        assert state["polls"] == 2
        assert state["requests"][-1][:2] == ("DELETE", "/v1/jobs/0123456789abcdef0123456789abcdef")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_ocr_pdf_discards_credential_echo_in_result_and_deletes_job(tmp_path):
    server, thread, state, endpoint = _fake_endpoint(result_body=b"Bearer fake-test-credential")
    try:
        pdf = tmp_path / "scan.pdf"
        pdf.write_bytes(b"%PDF-1.7\nfixture")
        with pytest.raises(OCRRequestError, match="response contained the API credential") as error:
            ocr_pdf(
                pdf,
                key_file=_private_key_file(tmp_path),
                endpoint=endpoint,
                poll_interval_seconds=0,
                timeout=3,
            )
        assert "fake-test-credential" not in str(error.value)
        assert state["requests"][-1][:2] == ("DELETE", "/v1/jobs/0123456789abcdef0123456789abcdef")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_ocr_pdf_rejects_key_file_with_broad_permissions(tmp_path):
    key_file = _private_key_file(tmp_path)
    key_file.chmod(0o644)
    pdf = tmp_path / "scan.pdf"
    pdf.write_bytes(b"%PDF-1.7\nfixture")

    with pytest.raises(OCRRequestError, match="mode 600"):
        ocr_pdf(pdf, key_file=key_file, endpoint="http://127.0.0.1:9/v1/ocr")


def test_http_error_reports_api_status_code_and_message_without_credential(tmp_path):
    server, thread, _, endpoint = _fake_endpoint()
    rejected_key = "fake-wrong-credential"
    try:
        pdf = tmp_path / "scan.pdf"
        pdf.write_bytes(b"%PDF-1.7\nfixture")
        with pytest.raises(OCRRequestError) as error:
            ocr_pdf(
                pdf,
                key_file=_private_key_file(tmp_path, rejected_key),
                endpoint=endpoint,
                timeout=3,
            )
        detail = str(error.value)
        assert "HTTP 401" in detail
        assert "unauthorized" in detail
        assert "client credential [redacted] rejected" in detail
        assert rejected_key not in detail
        assert "X-Api-Key" not in detail
        assert "Authorization" not in detail
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_cli_prints_sanitized_http_status_and_api_error_details(monkeypatch, capsys):
    def fail_request(*args, **kwargs):
        raise OCRRequestError("OCR service returned HTTP 401; unauthorized: client credential [redacted] rejected")

    monkeypatch.setattr(huckai_ocr, "ocr_file", fail_request)
    assert huckai_ocr.main(["scan.pdf"]) == 2
    captured = capsys.readouterr()
    assert "HTTP 401" in captured.err
    assert "unauthorized" in captured.err
    assert "client credential [redacted] rejected" in captured.err
    assert "Authorization" not in captured.err
    assert "X-Api-Key" not in captured.err
    assert "fake-wrong-credential" not in captured.err
