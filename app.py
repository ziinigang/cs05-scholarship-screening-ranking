
"""Flask app factory. Run: flask --app app run --debug"""
import os

from dotenv import load_dotenv

# Load environment variables before importing config or other app modules.
load_dotenv()

from flask import Flask, jsonify

import config
from db import get_connection, init_db


def create_app(db_path=None, auto_seed=True):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path or config.DB_PATH
    app.config["SECRET_KEY"] = os.environ.get(
        "SECRET_KEY", "dev-only-change-me"
    )
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    conn = get_connection(app.config["DB_PATH"])
    init_db(conn)
    empty = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    conn.close()

    if auto_seed and empty:  # Render's free plan has no permanent disk
        from scripts.seed import seed
        seed(app.config["DB_PATH"])

    from routes import (
        application_routes,
        auth_routes,
        page_routes,
        pipeline_routes,
    )

    for module in (
        auth_routes,
        application_routes,
        pipeline_routes,
        page_routes,
    ):
        app.register_blueprint(module.bp)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.errorhandler(404)
    def not_found(_):
        return jsonify({"error": "Not found"}), 404

    @app.errorhandler(500)
    def server_error(_):
        return jsonify({"error": "Something went wrong on the server"}), 500

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
