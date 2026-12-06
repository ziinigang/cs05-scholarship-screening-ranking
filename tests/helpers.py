import os
import tempfile
from unittest.mock import patch

from app import create_app

PASSWORD = "Test@1234"


def make_client():
    """Fresh seeded app on a temporary database. Province API is mocked (never the internet)."""
    tmp = tempfile.TemporaryDirectory()
    patcher = patch("routes.application_routes.get_provinces",
                    return_value=["Pangasinan", "La Union", "Tarlac"])
    patcher.start()
    app = create_app(os.path.join(tmp.name, "t.db"))
    return app.test_client(), tmp, patcher


def login(client, email, password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})
