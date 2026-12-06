"""PSGC province list (free API, no key). Timeout, error handling and a 24-hour cache."""
import time

import requests

import config
from pipeline.exceptions import PSGCServiceError

_cache = {"at": 0.0, "data": None}


def get_provinces(ttl=86400):
    now = time.time()
    if _cache["data"] and now - _cache["at"] < ttl:
        return _cache["data"]
    try:
        res = requests.get(config.PSGC_PROVINCES_URL, timeout=5)
        res.raise_for_status()
        names = sorted({item["name"] for item in res.json()})
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        raise PSGCServiceError("Province list is unavailable right now") from exc
    if not names:
        raise PSGCServiceError("Province list is unavailable right now")
    _cache["at"], _cache["data"] = now, names
    return names
