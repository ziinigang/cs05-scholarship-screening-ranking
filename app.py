"""Flask app factory. Run: flask --app app run --debug"""
import os
import tempfile

from dotenv import load_dotenv

# Load environment variables before importing config or other app modules.
load_dotenv()

from flask import Flask, jsonify, render_template, request  # noqa: E402

import config  # noqa: E402
from pipeline.exceptions import PSGCServiceError  # noqa: E402
from db import get_connection, init_db  # noqa: E402


def create_app(db_path=None, auto_seed=True):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path or config.DB_PATH
    app.config["UPLOAD_DIR"] = os.path.join(
        os.path.dirname(os.path.abspath(app.config["DB_PATH"])), "uploads")
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    # One image is at most 5 MB; the request limit leaves room for the form fields.
    app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 ** 2

    conn = get_connection(app.config["DB_PATH"])
    init_db(conn)
    empty = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    conn.close()

    if auto_seed and empty:
        from scripts.seed import seed
        with tempfile.TemporaryDirectory() as tmp:
            seed(app.config["DB_PATH"], os.path.join(tmp, "sample.csv"), only_if_empty=True)

    # Values the templates read (document checklist) come from config, not copied into HTML.
    app.jinja_env.globals.update(POLICY_VERSION=config.POLICY_VERSION,
                                 PRIVACY_CONTACT=os.environ.get("PRIVACY_CONTACT", "").strip(),
                                 DOCUMENT_TYPES=config.DOCUMENT_TYPES,
                                 REQUIRED_DOCUMENTS=config.REQUIRED_DOCUMENTS)

    from routes import (
        application_routes,
        auth_routes,
        document_routes,
        evaluation_routes,
        page_routes,
        pipeline_routes,
        scholarship_routes,
    )

    for module in (
        auth_routes,
        scholarship_routes,
        application_routes,
        document_routes,
        evaluation_routes,
        pipeline_routes,
        page_routes,
    ):
        app.register_blueprint(module.bp)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.errorhandler(PSGCServiceError)
    def geography_unavailable(exc):
        return jsonify({"error": str(exc)}), 503

    @app.errorhandler(404)
    def not_found(_):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Not found"}), 404
        return render_template("404.html"), 404

    @app.errorhandler(413)
    def too_large(_):
        return jsonify({"error": "The upload is too large (limit 8 MB per request)"}), 413

    @app.errorhandler(500)
    def server_error(_):
        return jsonify({"error": "Something went wrong on the server"}), 500

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
