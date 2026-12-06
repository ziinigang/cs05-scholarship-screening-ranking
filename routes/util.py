from flask import jsonify


def error(message, status):
    """One consistent error format for the whole API."""
    return jsonify({"error": message}), status
