"""Role checks for API routes."""
from functools import wraps

from flask import session

from routes.util import error


def roles(*allowed):
    """Require a logged-in user. If roles are given, the user must have one of them."""
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = session.get("user")
            if not user:
                return error("Login required", 401)
            if allowed and user["role"] not in allowed:
                return error("You do not have permission for this action", 403)
            return view(*args, **kwargs)
        return wrapper
    return decorator
