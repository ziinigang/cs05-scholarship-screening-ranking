"""Central settings. Weights and limits live here so the coordinator can change them."""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "data", "app.db"))
RAW_CSV = os.path.join(BASE_DIR, "data", "raw", "applications_sample.csv")

# Weighted scoring rule (must add up to 1.0)
WEIGHTS = {"gwa": 0.50, "income": 0.30, "residency": 0.10, "essay": 0.10}

# Philippine GWA scale: 1.00 is the best, 5.00 is failing
GWA_MIN, GWA_MAX = 1.00, 5.00
MAX_ELIGIBLE_GWA = 2.00          # eligibility rule
INCOME_CEILING = 250000.0        # annual family income limit (PHP)
TARGET_PROVINCES = {"Pangasinan"}  # residency rule

REQUIRED_FIELDS = ("student_no", "name", "gwa", "income", "province", "municipality")

# External APIs
PSGC_PROVINCES_URL = "https://psgc.gitlab.io/api/provinces/"   # PSGC data, no key needed
RESEND_URL = "https://api.resend.com/emails"                    # email API, key in .env
