"""Generic pages for browsing and managing any table.

One set of class-based views (list, detail, create, edit, delete) is written
once and configured per table with a TableConfig (see tables.py). This keeps
the code DRY: adding a new table means adding a config, not new views.
"""

from dataclasses import dataclass, field
from typing import Callable, Optional

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import path, reverse
from django.utils import formats, timezone
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView

from . import services


@dataclass
class TableConfig:
    """Describes one table: what to show, and what each type of user may do."""

    slug: str  # used in the web address, e.g. "customers"
    name: str  # used in URL names and the audit log, e.g. "customer"
    model: type
    title: str  # page heading, e.g. "Customers"
    singular: str  # e.g. "customer"
    columns: list  # [(heading, field name), ...] shown on the list page
    form_class: Optional[type] = None  # None means the table is read-only in the app
    allow_create: bool = True  # False for logins (people register instead)
    edit_admin_only: bool = False  # True for logins
    active_field: Optional[str] = None  # field used for soft delete, e.g. "customer_active"
    allow_delete: bool = True
    base_filter: dict = field(default_factory=dict)  # always applied to the records shown
    ordering: tuple = ()
    links: dict = field(default_factory=dict)  # {field name: URL name} to link related records
    hidden_fields: tuple = ("password",)
    delete_blocked_reason: Optional[Callable] = None  # (record, login) -> reason text or None
    read_only_note: str = ""

    # --- What the current user is allowed to do ---

    def can_create(self, login):
        return (
            bool(self.form_class)
            and self.allow_create
            and (login.is_admin or not self.edit_admin_only)
        )

    def can_edit(self, login, record):
        return bool(self.form_class) and (login.is_admin or not self.edit_admin_only)

    def can_delete(self, login, record):
        return login.is_admin and self.allow_delete and bool(self.active_field)

    def blocked_reason(self, login, record):
        if self.delete_blocked_reason:
            return self.delete_blocked_reason(record, login)
        return None

    # --- Records ---

    def queryset(self):
        records = self.model.objects.filter(**self.base_filter)
        if self.active_field:
            records = records.filter(**{self.active_field: True})
        return records.order_by(*self.ordering) if self.ordering else records

    def url(self, action, record=None):
        if record is None:
            return reverse(f"{self.name}_{action}")
        return reverse(f"{self.name}_{action}", args=[record.pk])


def display_value(value):
    """Turn a field value into friendly text for the page."""
    if value is None or value == "":
        return "-"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if hasattr(value, "tzinfo"):
        return formats.date_format(timezone.localtime(value), "d M Y, H:i")
    return str(value)


def cell(record, field_name, config):
    """The text for one cell, plus a link if the field points to another page."""
    value = getattr(record, field_name)
    link = None
    if field_name in config.links and value is not None:
        link = reverse(config.links[field_name], args=[value.pk])
    return {"text": display_value(value), "link": link}


class TableMixin(LoginRequiredMixin):
    """Shared by every table page: which table, and its permissions."""

    config: TableConfig = None

    def get_queryset(self):
        return self.config.queryset()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["config"] = self.config
        context["can_create"] = self.config.can_create(self.request.user)
        return context


class TableListView(TableMixin, ListView):
    """Every record in a table, 20 per page."""

    template_name = "rebates/table_list.html"
    paginate_by = 20

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["headings"] = [heading for heading, _ in self.config.columns]
        context["rows"] = [
            {
                "url": self.config.url("detail", record),
                "cells": [cell(record, name, self.config) for _, name in self.config.columns],
            }
            for record in context["object_list"]
        ]
        return context


class TableDetailView(TableMixin, DetailView):
    """All the fields of one record."""

    template_name = "rebates/table_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        record = self.object
        user = self.request.user
        context["fields"] = [
            {
                "label": model_field.verbose_name.replace("_", " ").capitalize(),
                **cell(record, model_field.name, self.config),
            }
            for model_field in record._meta.concrete_fields
            if model_field.name not in self.config.hidden_fields
        ]
        context["can_edit"] = self.config.can_edit(user, record)
        context["can_delete"] = self.config.can_delete(user, record)
        return context


class TableFormMixin(TableMixin):
    """Shared by the create and edit pages: saving, messages and the audit log."""

    template_name = "rebates/table_form.html"

    def get_form_class(self):
        return self.config.form_class

    def form_valid(self, form):
        is_new = form.instance.pk is None
        record = form.save()
        user = self.request.user
        action = "created" if is_new else "updated"
        services.log_record(
            user,
            "create" if is_new else "update",
            self.config.name,
            record.pk,
            f"{user} {action} {self.config.singular} '{record}'",
        )
        messages.success(self.request, f"{self.config.singular.capitalize()} '{record}' {action}.")
        return redirect(self.config.url("detail", record))

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class TableCreateView(TableFormMixin, CreateView):
    """Add a new record."""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not self.config.can_create(request.user):
            messages.error(request, f"You can't add {self.config.title.lower()}.")
            return redirect(self.config.url("list"))
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = f"Add {self.config.singular}"
        return context


class TableUpdateView(TableFormMixin, UpdateView):
    """Edit an existing record."""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            record = get_object_or_404(self.config.queryset(), pk=kwargs["pk"])
            if not self.config.can_edit(request.user, record):
                messages.error(request, f"You can't edit this {self.config.singular}.")
                return redirect(self.config.url("detail", record))
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = f"Edit {self.config.singular}: {self.object}"
        return context


class TableDeleteView(TableMixin, TemplateView):
    """Admins only: confirm, then soft delete (the record is hidden, never removed)."""

    template_name = "rebates/table_confirm_delete.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.record = get_object_or_404(self.config.queryset(), pk=kwargs["pk"])
        if not self.config.can_delete(request.user, self.record):
            services.logger.warning(
                "Blocked delete on %s #%s by %s", self.config.name, self.record.pk, request.user
            )
            messages.error(request, f"Only admins can delete {self.config.title.lower()}.")
            return redirect(self.config.url("detail", self.record))
        reason = self.config.blocked_reason(request.user, self.record)
        if reason:
            messages.error(request, reason)
            return redirect(self.config.url("detail", self.record))
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["record"] = self.record
        return context

    def post(self, request, *args, **kwargs):
        setattr(self.record, self.config.active_field, False)
        self.record.save(update_fields=[self.config.active_field])
        services.log_record(
            request.user,
            "delete",
            self.config.name,
            self.record.pk,
            f"{request.user} deleted {self.config.singular} '{self.record}' "
            "(soft delete, data kept)",
        )
        messages.success(request, f"{self.config.singular.capitalize()} '{self.record}' deleted.")
        return redirect(self.config.url("list"))


def table_urls(config):
    """The five web addresses for one table."""
    views = {"config": config}
    return [
        path(f"{config.slug}/", TableListView.as_view(**views), name=f"{config.name}_list"),
        path(f"{config.slug}/new/", TableCreateView.as_view(**views), name=f"{config.name}_create"),
        path(
            f"{config.slug}/<int:pk>/",
            TableDetailView.as_view(**views),
            name=f"{config.name}_detail",
        ),
        path(
            f"{config.slug}/<int:pk>/edit/",
            TableUpdateView.as_view(**views),
            name=f"{config.name}_edit",
        ),
        path(
            f"{config.slug}/<int:pk>/delete/",
            TableDeleteView.as_view(**views),
            name=f"{config.name}_delete",
        ),
    ]
