from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import services
from .forms import DecisionForm, ItemFormSet, JobForm, RegistrationForm
from .models import AuditLog, Job

# --- Accounts ---


def register(request):
    """Create a new Regular login and sign the user in."""
    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            new_login = form.save()
            login(request, new_login)
            messages.success(request, "Your account has been created.")
            return redirect("home")
        messages.error(request, "Please correct the errors below.")
    else:
        form = RegistrationForm()
    return render(request, "rebates/register.html", {"form": form})


@login_required
def logout_confirm(request):
    """Ask the user to confirm before logging out."""
    return render(request, "rebates/logout_confirm.html")


# --- Rebates ---


@login_required
def home(request):
    """Landing page: every rebate that hasn't been deleted, newest first."""
    jobs = (
        Job.objects.filter(job_deleted=False)
        .select_related("job_customer", "job_job_type", "job_step", "job_created_login")
        .order_by("-job_date")
    )
    return render(request, "rebates/home.html", {"jobs": jobs})


def _get_active_job(job_id):
    """Find a job by id, treating soft-deleted jobs as not found."""
    return get_object_or_404(Job, job_id=job_id, job_deleted=False)


def _save_items(formset, job):
    """Save the item lines. Removed lines are switched off (item_active), not deleted."""
    items = formset.save(commit=False)
    for item in items:
        item.item_job = job
        item.save()
    for removed_item in formset.deleted_objects:
        removed_item.item_active = False
        removed_item.save()


@login_required
def job_create(request):
    """Create a rebate with its items, and send it to the chosen approver."""
    if request.method == "POST":
        form = JobForm(request.POST)
        formset = ItemFormSet(request.POST, prefix="items")
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                job = form.save(commit=False)
                job.job_created_login = request.user
                job.job_step = services.get_step(services.SUBMITTED)
                job.save()
                _save_items(formset, job)
                services.update_total(job)
                services.submit_for_approval(
                    job, request.user, form.cleaned_data["approver"], is_new=True
                )
            messages.success(
                request, f"Rebate created and sent to {form.cleaned_data['approver']} for approval."
            )
            return redirect("job_detail", job_id=job.job_id)
        messages.error(request, "Please correct the errors below.")
    else:
        form = JobForm()
        formset = ItemFormSet(prefix="items")
    return render(
        request,
        "rebates/job_form.html",
        {
            "form": form,
            "formset": formset,
            "page_title": "Create rebate",
            "submit_label": "Create and send for approval",
        },
    )


@login_required
def job_edit(request, job_id):
    """Edit a rebate that isn't approved yet. Saving sends it back for approval."""
    job = _get_active_job(job_id)
    if not services.can_edit(job, request.user):
        messages.error(request, "This rebate has been approved and can no longer be edited.")
        return redirect("job_detail", job_id=job.job_id)

    active_items = job.items.filter(item_active=True)
    if request.method == "POST":
        form = JobForm(request.POST, instance=job)
        formset = ItemFormSet(request.POST, instance=job, queryset=active_items, prefix="items")
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                job = form.save()
                _save_items(formset, job)
                services.update_total(job)
                services.submit_for_approval(
                    job, request.user, form.cleaned_data["approver"], is_new=False
                )
            messages.success(
                request, f"Rebate updated and sent to {form.cleaned_data['approver']} for approval."
            )
            return redirect("job_detail", job_id=job.job_id)
        messages.error(request, "Please correct the errors below.")
    else:
        form = JobForm(instance=job, initial={"approver": services.current_approver(job)})
        formset = ItemFormSet(instance=job, queryset=active_items, prefix="items")
    return render(
        request,
        "rebates/job_form.html",
        {
            "form": form,
            "formset": formset,
            "job": job,
            "page_title": f"Edit rebate: {job.job_name}",
            "submit_label": "Save and send for approval",
        },
    )


@login_required
def job_detail(request, job_id):
    """One rebate: its details, items, approval history and activity log."""
    job = _get_active_job(job_id)
    user = request.user
    context = {
        "job": job,
        "items": job.items.filter(item_active=True),
        "approver": services.current_approver(job),
        "approvals": job.approvals.select_related("approval_login", "approval_step").order_by(
            "-approval_date", "-approval_id"
        ),
        "activity": AuditLog.objects.filter(audit_log_table="job", audit_log_record_id=job.job_id)
        .select_related("audit_log_login")
        .order_by("-audit_log_date", "-audit_log_id"),
        "can_edit": services.can_edit(job, user),
        "can_decide": services.can_decide(job, user),
        "can_delete": services.can_delete(job, user),
        "decision_form": DecisionForm(),
    }
    return render(request, "rebates/job_detail.html", context)


@login_required
@require_POST
def job_approve(request, job_id):
    """The chosen approver approves the rebate."""
    job = _get_active_job(job_id)
    form = DecisionForm(request.POST)
    reason = form.cleaned_data["reason"] if form.is_valid() else ""
    try:
        services.approve(job, request.user, reason)
        messages.success(request, "Rebate approved.")
    except services.WorkflowError as error:
        messages.error(request, str(error))
    return redirect("job_detail", job_id=job.job_id)


@login_required
@require_POST
def job_decline(request, job_id):
    """The chosen approver declines the rebate, with a reason."""
    job = _get_active_job(job_id)
    form = DecisionForm(request.POST)
    reason = form.cleaned_data["reason"] if form.is_valid() else ""
    try:
        services.decline(job, request.user, reason)
        messages.success(request, "Rebate declined. The creator can now edit it and send it back.")
    except services.WorkflowError as error:
        messages.error(request, str(error))
    return redirect("job_detail", job_id=job.job_id)


@login_required
def job_delete(request, job_id):
    """Ask an admin to confirm, then soft delete the rebate (nothing is removed)."""
    job = _get_active_job(job_id)
    if not services.can_delete(job, request.user):
        messages.error(request, "Only admins can delete rebates.")
        return redirect("job_detail", job_id=job.job_id)
    if request.method == "POST":
        services.soft_delete(job, request.user)
        messages.success(request, f"Rebate '{job.job_name}' has been deleted.")
        return redirect("home")
    return render(request, "rebates/job_confirm_delete.html", {"job": job})
