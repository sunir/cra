import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from cra_forms.huckai_ocr import OCRRequestError, ocr_pdf


class _OCRHandler(BaseHTTPRequestHandler):
    received = []

    def do_POST(self):  # noqa: N802
        length = int(self.headers["Content-Length"])
        body = self.rfile.read(length)
        self.__class__.received.append((self.path, dict(self.headers), body))
        response = json.dumps({"text": "sample OCR result"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, format, *args):  # noqa: A002
        # Keep the fake server quiet, like the production client must be.
        return


def _private_key_file(tmp_path):
    config = tmp_path / "config"
    config.mkdir(mode=0o700)
    config.chmod(0o700)
    key_file = config / "ocr-api.key"
    key_file.write_text("fake-test-credential\n", encoding="utf-8")
    key_file.chmod(0o600)
    return key_file


def test_ocr_pdf_posts_pdf_and_required_headers_to_fake_endpoint(tmp_path, caplog):
    _OCRHandler.received = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _OCRHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        pdf = tmp_path / "scan.pdf"
        source_bytes = b"%PDF-1.7\nfixture scanned page\n%%EOF"
        pdf.write_bytes(source_bytes)

        result = ocr_pdf(
            pdf,
            key_file=_private_key_file(tmp_path),
            endpoint=f"http://127.0.0.1:{server.server_port}/v1/ocr",
            timeout=3,
        )

        assert json.loads(result) == {"text": "sample OCR result"}
        assert len(_OCRHandler.received) == 1
        path, headers, body = _OCRHandler.received[0]
        assert path == "/v1/ocr"
        assert headers["Authorization"] == "Bearer fake-test-credential"
        assert headers["X-Client-Id"] == "cra"
        assert headers["Content-Type"] == "application/pdf"
        assert body == source_bytes
        assert "fake-test-credential" not in caplog.text
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_ocr_pdf_rejects_wrong_key_permissions_without_request(tmp_path):
    key_file = _private_key_file(tmp_path)
    key_file.chmod(0o644)
    pdf = tmp_path / "scan.pdf"
    pdf.write_bytes(b"%PDF-1.7\nfixture")

    with pytest.raises(OCRRequestError, match="mode 600"):
        ocr_pdf(pdf, key_file=key_file, endpoint="http://127.0.0.1:9/v1/ocr")


def test_ocr_pdf_discards_response_that_echoes_credential(tmp_path):
    class EchoHandler(_OCRHandler):
        def do_POST(self):  # noqa: N802
            body = self.headers["Authorization"].encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), EchoHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        pdf = tmp_path / "scan.pdf"
        pdf.write_bytes(b"%PDF-1.7\nfixture")
        with pytest.raises(OCRRequestError, match="response contained the API credential") as error:
            ocr_pdf(pdf, key_file=_private_key_file(tmp_path), endpoint=f"http://127.0.0.1:{server.server_port}/v1/ocr")
        assert "fake-test-credential" not in str(error.value)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
