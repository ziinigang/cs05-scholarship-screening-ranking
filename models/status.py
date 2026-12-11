"""What the applicant sees: one tracking status built from the screening result and the decision.

Screening status (set by the pipeline): pending, eligible, ineligible.
Committee decision (latest evaluation): approve, reject, hold, waitlist, or none yet.
"""

PENDING, UNDER_REVIEW = "Pending", "Under Review"
APPROVED, REJECTED, WAITLISTED = "Approved", "Rejected", "Waitlisted"

TRACKING_STATUSES = (PENDING, UNDER_REVIEW, APPROVED, REJECTED, WAITLISTED)

_FINAL = {"approve": APPROVED, "reject": REJECTED, "waitlist": WAITLISTED}


def tracking_status(screening_status, decision):
    """Map (screening status, latest decision) to one of the five tracking statuses."""
    if decision in _FINAL:
        return _FINAL[decision]
    if screening_status == "pending":
        return PENDING            # not screened yet (or missing documents / essay score)
    return UNDER_REVIEW           # screened, waiting for the committee, or put on hold
