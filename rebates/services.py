"""Business rules for rebate jobs: submitting, approving, declining and deleting.

Keeping these rules here (rather than in the views) means every page uses
the same checks, and the rules can be unit tested on their own.
"""

import logging

from django.db import transaction
from django.utils import timezone

from .models import Approval, AuditLog, Step

# Workflow events are written to the server log (visible in Render's logs)
logger = logging.getLogger(__name__)

# Step names used by the workflow (these rows live in the step table)
SUBMITTED = "Submitted"
UNDER_REVIEW = "Under Review"
APPROVED = "Approved"
REJECTED = "Rejected"

# A decision can only be made while a job is waiting for approval
DECIDABLE_STEPS = {SUBMITTED, UNDER_REVIEW}

# Once a job reaches one of these steps it can no longer be edited
LOCKED_STEPS = {APPROVED, "Invoiced", "Paid", "Cancelled", "Closed"}

# Steps the approval workflow relies on: these cannot be renamed or deleted
WORKFLOW_STEPS = {SUBMITTED, UNDER_REVIEW, APPROVED, REJECTED}


class WorkflowError(Exception):
    """Raised when someone tries an action the workflow does not allow."""


def get_step(name):
    """Return the step with this name, creating it if it does not exist yet."""
    step, _ = Step.objects.get_or_create(step_name=name)
    return step


def log_record(login, change, table, record_id, details=""):
    """Write one entry to the audit log for any table, and to the server log."""
    AuditLog.objects.create(
        audit_log_login=login,
        audit_log_change=change,
        audit_log_table=table,
        audit_log_record_id=record_id,
        audit_log_details=details[:255],
    )
    logger.info("%s %s #%s by %s: %s", change, table, record_id, login, details)


def log_change(login, change, job, details=""):
    """Write one entry to the audit log for this job."""
    log_record(login, change, "job", job.job_id, details)


def current_approver(job):
    """The approver named on the job's latest 'Submitted' approval row, if any."""
    latest = (
        job.approvals.filter(approval_step__step_name=SUBMITTED)
        .order_by("-approval_date", "-approval_id")
        .first()
    )
    return latest.approval_login if latest else None


def update_total(job):
    """Set the job's price to the total of its active items."""
    job.job_price = sum(item.item_price for item in job.items.filter(item_active=True))
    job.save(update_fields=["job_price"])


# --- Permission checks (used by the views and templates) ---


def can_edit(job, login):
    """Any logged-in user can edit a job until it is approved."""
    return not job.job_deleted and job.job_step.step_name not in LOCKED_STEPS


def can_decide(job, login):
    """Only the chosen approver (an admin) can approve or decline, while it is waiting."""
    return (
        not job.job_deleted
        and job.job_step.step_name in DECIDABLE_STEPS
        and login.is_admin
        and current_approver(job) == login
    )


def can_delete(job, login):
    """Only admins can delete, and a job can only be deleted once."""
    return login.is_admin and not job.job_deleted


# --- Workflow actions ---


@transaction.atomic
def submit_for_approval(job, submitted_by, approver, is_new):
    """Send a new or edited job to the chosen approver."""
    if not approver.is_admin:
        raise WorkflowError("The approver must be an admin.")
    job.job_step = get_step(SUBMITTED)
    job.save(update_fields=["job_step"])
    Approval.objects.create(
        approval_job=job,
        approval_login=approver,
        approval_step=job.job_step,
        approval_reason=f"Sent for approval by {submitted_by}",
    )
    action = "created" if is_new else "edited"
    log_change(
        submitted_by,
        "create" if is_new else "update",
        job,
        f"{submitted_by} {action} the rebate and sent it to {approver} for approval",
    )


@transaction.atomic
def approve(job, login, reason=""):
    """Approve a waiting job. Only its chosen approver can do this."""
    if not can_decide(job, login):
        logger.warning("Blocked approve on job #%s by %s", job.job_id, login)
        raise WorkflowError("Only the chosen approver can approve this rebate right now.")
    _record_decision(job, login, APPROVED, reason or "Approved")
    log_change(login, "approve", job, f"{login} approved the rebate. {reason}".strip())


@transaction.atomic
def decline(job, login, reason):
    """Decline a waiting job. A reason is required so the creator knows what to fix."""
    if not can_decide(job, login):
        logger.warning("Blocked decline on job #%s by %s", job.job_id, login)
        raise WorkflowError("Only the chosen approver can decline this rebate right now.")
    if not reason or not reason.strip():
        raise WorkflowError("Please give a reason for declining.")
    _record_decision(job, login, REJECTED, reason.strip())
    log_change(login, "decline", job, f"{login} declined the rebate: {reason.strip()}")


def _record_decision(job, login, step_name, reason):
    """Move the job to the decided step and add the decision to its approval history."""
    job.job_step = get_step(step_name)
    job.save(update_fields=["job_step"])
    Approval.objects.create(
        approval_job=job,
        approval_login=login,
        approval_step=job.job_step,
        approval_reason=reason[:255],
    )


@transaction.atomic
def soft_delete(job, login):
    """Hide a job without removing any data. Admins only."""
    if not can_delete(job, login):
        logger.warning("Blocked delete on job #%s by %s", job.job_id, login)
        raise WorkflowError("Only admins can delete rebates.")
    job.job_deleted = True
    job.job_deleted_login = login
    job.job_deleted_date = timezone.now()
    job.save(update_fields=["job_deleted", "job_deleted_login", "job_deleted_date"])
    log_change(login, "delete", job, f"{login} deleted the rebate (soft delete, data kept)")
