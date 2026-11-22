from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Django's built-in User model is used as the "login" table
LOGIN_MODEL = settings.AUTH_USER_MODEL


class Customer(models.Model):
    """A customer who can receive rebates."""

    customer_id = models.AutoField(primary_key=True)
    customer_date = models.DateTimeField(auto_now_add=True)
    customer_name = models.CharField(max_length=150)
    customer_address_line_1 = models.CharField(max_length=150)
    customer_address_line_2 = models.CharField(max_length=150, blank=True)
    customer_address_line_3 = models.CharField(max_length=150, blank=True)
    customer_town = models.CharField(max_length=100)
    customer_postcode = models.CharField(max_length=10)
    customer_email = models.EmailField()
    customer_active = models.BooleanField(default=True)
    customer_vat_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )

    class Meta:
        db_table = "customer"
        ordering = ["customer_name"]

    def __str__(self):
        return self.customer_name


class JobType(models.Model):
    """The kind of job, e.g. Rebate."""

    job_type_id = models.AutoField(primary_key=True)
    job_type_date = models.DateTimeField(auto_now_add=True)
    job_type_name = models.CharField(max_length=100, unique=True)
    job_type_active = models.BooleanField(default=True)

    class Meta:
        db_table = "job_type"
        ordering = ["job_type_name"]

    def __str__(self):
        return self.job_type_name


class Step(models.Model):
    """A stage in the job workflow, e.g. Draft, Submitted, Approved."""

    step_id = models.AutoField(primary_key=True)
    step_date = models.DateTimeField(auto_now_add=True)
    step_name = models.CharField(max_length=100, unique=True)
    step_active = models.BooleanField(default=True)

    class Meta:
        db_table = "step"

    def __str__(self):
        return self.step_name


class Job(models.Model):
    """A job for a customer, e.g. a rebate, made up of items."""

    job_id = models.AutoField(primary_key=True)
    job_date = models.DateTimeField(auto_now_add=True)
    job_job_type = models.ForeignKey(JobType, on_delete=models.PROTECT)
    job_name = models.CharField(max_length=150)
    job_step = models.ForeignKey(Step, on_delete=models.PROTECT)
    job_customer = models.ForeignKey(Customer, on_delete=models.PROTECT)
    job_created_login = models.ForeignKey(
        LOGIN_MODEL, on_delete=models.PROTECT, related_name="jobs_created"
    )
    job_price = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    job_invoice_value = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    job_invoice_date = models.DateTimeField(null=True, blank=True)
    job_invoice_number = models.CharField(max_length=50, blank=True)
    # Soft delete: the row is kept, just marked as deleted
    job_deleted = models.BooleanField(default=False)
    job_deleted_login = models.ForeignKey(
        LOGIN_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="jobs_deleted",
    )
    job_deleted_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "job"
        ordering = ["-job_date"]

    def __str__(self):
        return f"{self.job_name} ({self.job_customer})"


class Item(models.Model):
    """A line on a job, with a price and notes."""

    item_id = models.AutoField(primary_key=True)
    item_date = models.DateTimeField(auto_now_add=True)
    item_name = models.CharField(max_length=150)
    item_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    item_note = models.CharField(max_length=255, blank=True)
    item_active = models.BooleanField(default=True)
    item_job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="items")

    class Meta:
        db_table = "item"

    def __str__(self):
        return self.item_name


class Approval(models.Model):
    """One approval decision on a job, keeping a full history."""

    approval_id = models.AutoField(primary_key=True)
    approval_date = models.DateTimeField(auto_now_add=True)
    approval_job = models.ForeignKey(
        Job, on_delete=models.PROTECT, related_name="approvals"
    )
    approval_login = models.ForeignKey(LOGIN_MODEL, on_delete=models.PROTECT)
    approval_step = models.ForeignKey(Step, on_delete=models.PROTECT)
    approval_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = "approval"
        ordering = ["-approval_date"]

    def __str__(self):
        return f"{self.approval_job} - {self.approval_step}"


class AuditLog(models.Model):
    """A record of who changed what, and when."""

    audit_log_id = models.AutoField(primary_key=True)
    audit_log_login = models.ForeignKey(
        LOGIN_MODEL, on_delete=models.SET_NULL, null=True
    )
    audit_log_date = models.DateTimeField(auto_now_add=True)
    audit_log_change = models.CharField(max_length=50)
    audit_log_details = models.CharField(max_length=255, blank=True)
    audit_log_table = models.CharField(max_length=50)
    audit_log_record_id = models.IntegerField()

    class Meta:
        db_table = "audit_log"
        ordering = ["-audit_log_date"]

    def __str__(self):
        return f"{self.audit_log_change} {self.audit_log_table} #{self.audit_log_record_id}"