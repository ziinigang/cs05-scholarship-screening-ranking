import io
import os
import struct
import tempfile
import zlib
from contextlib import ExitStack
from unittest.mock import patch

from app import create_app

PASSWORD = "Test@1234"


def make_client():
    """Fresh seeded app on a temporary database. Province API is mocked (never the internet)."""
    tmp = tempfile.TemporaryDirectory()
    patcher = ExitStack()
    patcher.enter_context(patch.dict(os.environ, {"EMAIL_API_KEY": "", "EMAIL_FROM": "",
                                                 "APP_BASE_URL": ""}))
    patcher.enter_context(patch("routes.application_routes.get_provinces",
                                return_value=["Pangasinan", "La Union", "Tarlac"]))
    app = create_app(os.path.join(tmp.name, "t.db"))
    return app.test_client(), tmp, patcher


def login(client, email, password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def png_bytes(width=4, height=4):
    """A real, tiny PNG image for upload tests."""
    raw = b"".join(b"\x00" + b"\x22\x8b\x22" * width for _ in range(height))

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def upload(client, app_id, doc_type, data=None, filename="proof.png"):
    payload = {"doc_type": doc_type,
               "file": (io.BytesIO(png_bytes() if data is None else data), filename)}
    result = client.post(f"/api/applications/{app_id}/documents", data=payload,
                         content_type="multipart/form-data")
    # Werkzeug can spool a large multipart request to a temporary file.
    result.request.input_stream.close()
    return result


def upload_required(client, app_id):
    """Upload both required documents (report card / Form 137 and barangay certificate)."""
    for doc_type in ("gwa_proof", "residency_proof"):
        response = upload(client, app_id, doc_type)
        assert response.status_code == 201, response.get_json()
