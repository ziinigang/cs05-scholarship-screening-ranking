"""Document uploads (image evidence). The file type is read from its first bytes, not its name."""
import os
import secrets

import config
from pipeline.exceptions import DocumentError

# Magic numbers (file signatures) of the image types we accept.
_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpeg"),
)


def detect_image_type(head):
    """Return 'png', 'jpeg' or 'webp' from the first bytes of a file, or None."""
    for signature, kind in _SIGNATURES:
        if head.startswith(signature):
            return kind
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def format_size(num_bytes):
    """Human-readable size, for example 1536 -> '1.5 KB', 3 * 1024**2 -> '3.0 MB'."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 ** 2:
        whole, rest = divmod(num_bytes, 1024)            # same as // and %
        return f"{whole + rest / 1024:.1f} KB"
    return f"{num_bytes / 1024 ** 2:.1f} MB"


def validate_upload(doc_type, data):
    """Check one uploaded document. Returns the image kind or raises DocumentError."""
    if doc_type not in config.DOCUMENT_TYPES:
        raise DocumentError("Document type must be one of: " + ", ".join(config.DOCUMENT_TYPES))
    if not data:
        raise DocumentError("Choose an image file to upload")
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise DocumentError(
            f"Image is too large ({format_size(len(data))}); the limit is "
            f"{format_size(config.MAX_UPLOAD_BYTES)}")
    kind = detect_image_type(data[:16])
    if kind is None:
        raise DocumentError("Only PNG, JPEG or WEBP images are accepted")
    return kind


def save_upload(folder, application_id, doc_type, data, kind):
    """Write the image under a random name (never the user's file name). Returns the name."""
    os.makedirs(folder, exist_ok=True)
    stored = f"app{application_id}_{doc_type}_{secrets.token_hex(8)}.{'jpg' if kind == 'jpeg' else kind}"
    with open(os.path.join(folder, stored), "wb") as handle:
        handle.write(data)
    return stored


def remove_file(folder, stored_name):
    """Delete a stored file; a file that is already gone is not an error."""
    try:
        os.remove(os.path.join(folder, os.path.basename(stored_name)))
    except FileNotFoundError:
        pass
