"""Small helpers used in the rebate templates."""

from django import template

register = template.Library()

# Bootstrap colour for each step, so statuses are easy to spot at a glance
STATUS_COLOURS = {
    "Draft": "secondary",
    "Submitted": "primary",
    "Under Review": "info",
    "Approved": "success",
    "Rejected": "danger",
    "Invoiced": "dark",
    "Paid": "success",
    "On Hold": "warning",
    "Cancelled": "secondary",
    "Closed": "dark",
}


@register.filter
def status_colour(step):
    """Usage: {{ job.job_step|status_colour }} gives e.g. 'success'."""
    return STATUS_COLOURS.get(str(step), "secondary")
