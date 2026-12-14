"""Central settings. Weights and limits live here so the coordinator can change them."""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
POLICY_VERSION = "draft-2026-12-14"
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "data", "app.db"))
RAW_CSV = os.path.join(BASE_DIR, "data", "raw", "applications_sample.csv")

# Weighted scoring rule (must add up to 1.0)
WEIGHTS = {"gwa": 0.50, "income": 0.35, "residency": 0.15}

# Philippine GWA scale: 1.00 is the best, 5.00 is failing
GWA_MIN, GWA_MAX = 1.00, 5.00
MAX_ELIGIBLE_GWA = 2.00          # default eligibility rule (each scholarship can set its own)
INCOME_CEILING = 250000.0        # default annual family income limit (PHP)
TARGET_PROVINCES = {"Pangasinan"}  # default residency rule

REQUIRED_FIELDS = ("student_no", "name", "gwa", "income", "province", "municipality")

# Applications imported from a CSV without a scholarship_id are filed under this scholarship.
DEFAULT_SCHOLARSHIP_ID = 1

# Scholarship programs
SCHOLARSHIP_STATES = ("open", "closed")          # set by the coordinator
SCHOLARSHIP_TITLE_MAX = 120
SCHOLARSHIP_DESCRIPTION_MAX = 1000
SCHOLARSHIP_SLOTS_MAX = 1000

# Committee decisions and what the applicant sees for each one
DECISIONS = ("approve", "reject", "hold", "waitlist")
DECISION_LABELS = {
    "approve": "Approved",
    "reject": "Rejected",
    "hold": "On Hold",
    "waitlist": "Waitlisted",
}

# Required documents (image evidence)
DOCUMENT_TYPES = {
    "gwa_proof": "Grade 12 report card or Form 137",
    "residency_proof": "Barangay certificate of residency",
    "income_proof": "Proof of family income (optional)",
}
REQUIRED_DOCUMENTS = frozenset({"gwa_proof", "residency_proof"})
MAX_UPLOAD_BYTES = 5 * 1024 ** 2          # 5 MB per image
ALLOWED_IMAGE_TYPES = {"png": "image/png", "jpeg": "image/jpeg", "webp": "image/webp"}

# External APIs
PSGC_PROVINCES_URL = "https://psgc.gitlab.io/api/provinces/"   # PSGC data, no key needed
RESEND_URL = "https://api.resend.com/emails"                    # email API, key in .env
