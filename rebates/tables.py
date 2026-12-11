"""Which tables can be browsed in the app, and the rules for each one.

Rebates (jobs) have their own pages in views.py because of the approval
workflow; every other table uses the generic pages in table_views.py.
"""

from .forms import CustomerForm, JobTypeForm, LoginEditForm, StepForm
from .models import (
    ADMIN_TYPE,
    Approval,
    AuditLog,
    Customer,
    Item,
    JobType,
    Login,
    LoginType,
    Step,
)
from .services import WORKFLOW_STEPS
from .table_views import TableConfig


def step_delete_blocked(step, login):
    """The steps the approval workflow depends on cannot be deleted."""
    if step.step_name in WORKFLOW_STEPS:
        return f"'{step.step_name}' is used by the approval workflow and cannot be deleted."
    return None


def login_delete_blocked(target, login):
    """Admins can't delete themselves, and at least one admin must remain."""
    if target.pk == login.pk:
        return "You can't delete your own login."
    if target.is_admin:
        other_admins = Login.objects.filter(
            login_login_type__login_type_name=ADMIN_TYPE, login_active=True
        ).exclude(pk=target.pk)
        if not other_admins.exists():
            return "At least one admin login must remain."
    return None


TABLES = [
    TableConfig(
        slug="customers",
        name="customer",
        model=Customer,
        title="Customers",
        singular="customer",
        columns=[
            ("Name", "customer_name"),
            ("Town", "customer_town"),
            ("Postcode", "customer_postcode"),
            ("Email", "customer_email"),
            ("VAT %", "customer_vat_percent"),
        ],
        form_class=CustomerForm,
        active_field="customer_active",
        ordering=("customer_name",),
    ),
    TableConfig(
        slug="job-types",
        name="jobtype",
        model=JobType,
        title="Job types",
        singular="job type",
        columns=[("Name", "job_type_name"), ("Created", "job_type_date")],
        form_class=JobTypeForm,
        active_field="job_type_active",
        ordering=("job_type_name",),
    ),
    TableConfig(
        slug="steps",
        name="step",
        model=Step,
        title="Steps",
        singular="step",
        columns=[("Name", "step_name"), ("Created", "step_date")],
        form_class=StepForm,
        active_field="step_active",
        ordering=("step_id",),
        delete_blocked_reason=step_delete_blocked,
    ),
    TableConfig(
        slug="logins",
        name="login",
        model=Login,
        title="Logins",
        singular="login",
        columns=[
            ("First name", "login_name_first"),
            ("Last name", "login_name_last"),
            ("Email", "login_email"),
            ("Login type", "login_login_type"),
        ],
        form_class=LoginEditForm,
        allow_create=False,
        edit_admin_only=True,
        active_field="login_active",
        ordering=("login_name_first", "login_name_last"),
        delete_blocked_reason=login_delete_blocked,
        read_only_note=(
            "New logins are created by registering. Only admins can edit or delete logins."
        ),
    ),
    TableConfig(
        slug="login-types",
        name="logintype",
        model=LoginType,
        title="Login types",
        singular="login type",
        columns=[
            ("Name", "login_type_name"),
            ("Description", "login_type_description"),
            ("Active", "login_type_active"),
        ],
        ordering=("login_type_id",),
        read_only_note="Login types control permissions in the code, so they are read-only here.",
    ),
    TableConfig(
        slug="items",
        name="item",
        model=Item,
        title="Items",
        singular="item",
        columns=[
            ("Item", "item_name"),
            ("Rebate", "item_job"),
            ("Price (£)", "item_price"),
            ("Note", "item_note"),
        ],
        active_field="item_active",
        allow_delete=False,
        base_filter={"item_job__job_deleted": False},
        ordering=("-item_id",),
        links={"item_job": "job_detail"},
        read_only_note="Items are added, edited and removed on their rebate's page.",
    ),
    TableConfig(
        slug="approvals",
        name="approval",
        model=Approval,
        title="Approvals",
        singular="approval",
        columns=[
            ("Date", "approval_date"),
            ("Rebate", "approval_job"),
            ("Step", "approval_step"),
            ("By / assigned to", "approval_login"),
            ("Reason", "approval_reason"),
        ],
        base_filter={"approval_job__job_deleted": False},
        ordering=("-approval_date", "-approval_id"),
        links={"approval_job": "job_detail"},
        read_only_note="Approvals are recorded automatically by the approval workflow.",
    ),
    TableConfig(
        slug="audit-log",
        name="auditlog",
        model=AuditLog,
        title="Audit log",
        singular="audit log entry",
        columns=[
            ("Date", "audit_log_date"),
            ("By", "audit_log_login"),
            ("Change", "audit_log_change"),
            ("Table", "audit_log_table"),
            ("Record", "audit_log_record_id"),
            ("Details", "audit_log_details"),
        ],
        ordering=("-audit_log_date", "-audit_log_id"),
        read_only_note="The audit log is a permanent record, so it can never be edited or deleted.",
    ),
]
