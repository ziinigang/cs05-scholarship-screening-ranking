"""Required documents: image evidence uploaded by the applicant, viewed by staff."""
import os

from flask import Blueprint, jsonify, request, send_from_directory, session

import config
from auth import roles
from db import open_db
from pipeline.exceptions import DocumentError
from routes.common import owned_or_staff, upload_folder
from routes.util import error
from services.documents import format_size, remove_file, save_upload, validate_upload

bp = Blueprint("documents", __name__)


def _public(doc):
    return {
        "id": doc["id"],
        "application_id": doc["application_id"],
        "doc_type": doc["doc_type"],
        "label": config.DOCUMENT_TYPES[doc["doc_type"]],
        "required": doc["doc_type"] in config.REQUIRED_DOCUMENTS,
        "original_name": doc["original_name"],
        "mime_type": doc["mime_type"],
        "size": format_size(doc["size_bytes"]),
        "uploaded_at": doc["uploaded_at"],
        "url": f"/api/documents/{doc['id']}/file",
    }


@bp.get("/api/document-types")
def document_types():
    """The checklist the application form shows."""
    return jsonify({"document_types": [
        {"doc_type": key, "label": label, "required": key in config.REQUIRED_DOCUMENTS}
        for key, label in config.DOCUMENT_TYPES.items()
    ], "max_bytes": config.MAX_UPLOAD_BYTES, "max_size": format_size(config.MAX_UPLOAD_BYTES)})


@bp.get("/api/applications/<int:app_id>/documents")
@roles()
def list_documents(app_id):
    conn = open_db()
    row, problem = owned_or_staff(conn, app_id)
    if problem:
        conn.close()
        return problem
    docs = conn.execute("SELECT * FROM documents WHERE application_id = ? ORDER BY doc_type",
                        (app_id,)).fetchall()
    conn.close()
    uploaded = {d["doc_type"] for d in docs}
    missing = sorted(config.REQUIRED_DOCUMENTS - uploaded) if row["user_id"] else []
    return jsonify({"documents": [_public(d) for d in docs], "missing": missing})


@bp.post("/api/applications/<int:app_id>/documents")
@roles("applicant")
def upload_document(app_id):
    """multipart/form-data: doc_type, file. Replaces an earlier upload of the same type."""
    conn = open_db()
    row, problem = owned_or_staff(conn, app_id)
    if problem:
        conn.close()
        return problem
    if row["status"] != "pending":
        conn.close()
        return error("Documents can only be changed while the application is pending", 409)

    doc_type = (request.form.get("doc_type") or "").strip()
    upload = request.files.get("file")
    data = upload.read(config.MAX_UPLOAD_BYTES + 1) if upload else b""
    try:
        kind = validate_upload(doc_type, data)
    except DocumentError as exc:
        conn.close()
        return error(str(exc), 400)

    old = conn.execute("SELECT * FROM documents WHERE application_id = ? AND doc_type = ?",
                       (app_id, doc_type)).fetchone()
    stored = save_upload(upload_folder(), app_id, doc_type, data, kind)
    original = os.path.basename(upload.filename or f"{doc_type}.{kind}")[:120]
    if old:
        remove_file(upload_folder(), old["stored_name"])
        conn.execute("DELETE FROM documents WHERE id = ?", (old["id"],))
    cur = conn.execute(
        "INSERT INTO documents (application_id, doc_type, stored_name, original_name,"
        " mime_type, size_bytes) VALUES (?,?,?,?,?,?)",
        (app_id, doc_type, stored, original, config.ALLOWED_IMAGE_TYPES[kind], len(data)))
    conn.commit()
    doc = conn.execute("SELECT * FROM documents WHERE id = ?", (cur.lastrowid,)).fetchone()
    conn.close()
    return jsonify(_public(doc)), 201


def _document_for_user(conn, doc_id):
    doc = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    if doc is None:
        return None, None, error("Document not found", 404)
    row, problem = owned_or_staff(conn, doc["application_id"])
    if problem:
        # Do not reveal that another applicant's document exists.
        return None, None, error("Document not found", 404)
    return doc, row, None


@bp.get("/api/documents/<int:doc_id>/file")
@roles()
def document_file(doc_id):
    conn = open_db()
    doc, _, problem = _document_for_user(conn, doc_id)
    conn.close()
    if problem:
        return problem
    path = os.path.join(upload_folder(), os.path.basename(doc["stored_name"]))
    if not os.path.exists(path):
        return error("The file is no longer on the server. Please upload it again.", 404)
    return send_from_directory(upload_folder(), os.path.basename(doc["stored_name"]),
                               mimetype=doc["mime_type"], max_age=0)


@bp.delete("/api/documents/<int:doc_id>")
@roles("applicant")
def delete_document(doc_id):
    conn = open_db()
    doc, row, problem = _document_for_user(conn, doc_id)
    if problem:
        conn.close()
        return problem
    if row["status"] != "pending" or row["user_id"] != session["user"]["id"]:
        conn.close()
        return error("Documents can only be removed while the application is pending", 409)
    remove_file(upload_folder(), doc["stored_name"])
    conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    conn.commit()
    conn.close()
    return "", 204
