from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Django's built-in User model is used as the "login" table
LOGIN_MODEL = settings.AUTH_USER_MODEL


ADMIN_TYPE = "Admin"
REGULAR_TYPE = "Regular"


class LoginType(models.Model):
    """The kind of user, e.g. Admin or Regular."""

    login_type_id = models.AutoField(primary_key=True)
    login_type_date = models.DateTimeField(auto_now_add=True)
    login_type_name = models.CharField(max_length=50, unique=True)
    login_type_description = models.CharField(max_length=255, blank=True)
    login_type_active = models.BooleanField(default=True)

    class Meta:
        db_table = "login_type"

    def __str__(self):
        return self.login_type_name

    

class LoginManager(BaseUserManager):
    """Creates Login records (used by registration, createsuperuser and the seed script)."""

    def create_user(self, login_email, password=None, login_type_name=REGULAR_TYPE, **extra_fields):
        if not login_email:
            raise ValueError("An email address is required.")
        login_type, _ = LoginType.objects.get_or_create(login_type_name=login_type_name)
        login = self.model(
            login_email=self.normalize_email(login_email),
            login_login_type=login_type,
            **extra_fields,
        )
        login.set_password(password)  # stores the password securely (hashed)
        login.save(using=self._db)
        return login

    def create_superuser(self, login_email, password=None, **extra_fields):
        """An admin login, used by 'python manage.py createsuperuser'."""
        return self.create_user(login_email, password, login_type_name=ADMIN_TYPE, **extra_fields)



class Login(AbstractBaseUser):
    """A person who uses the app. Matches the 'login' table in the ERD."""

    login_id = models.AutoField(primary_key=True)
    login_date = models.DateTimeField(auto_now_add=True)
    login_name_first = models.CharField(max_length=150)
    login_name_last = models.CharField(max_length=150)
    login_email = models.EmailField(unique=True)
    login_login_type = models.ForeignKey(LoginType, on_delete=models.PROTECT)
    login_active = models.BooleanField(default=True)

    # Django's password field, renamed to follow the ERD naming convention.
    # Only a secure hash of the password is ever stored.
    password = models.CharField(max_length=128, db_column="login_password")

    # Not needed for this version; planned as future work
    last_login = None

    objects = LoginManager()

    # Users log in with their email address
    USERNAME_FIELD = "login_email"
    EMAIL_FIELD = "login_email"
    REQUIRED_FIELDS = ["login_name_first", "login_name_last"]

    class Meta:
        db_table = "login"

    def __str__(self):
        return f"{self.login_name_first} {self.login_name_last}"

    # --- Properties Django expects, mapped to the ERD fields ---

    @property
    def is_active(self):
        """Django only lets active logins sign in."""
        return self.login_active

    @property
    def is_admin(self):
        """True if this login's type is Admin."""
        return self.login_login_type.login_type_name == ADMIN_TYPE

    @property
    def is_staff(self):
        """Only Admin logins can use the /admin site."""
        return self.is_admin

    def has_perm(self, perm, obj=None):
        return self.is_admin and self.login_active

    def has_module_perms(self, app_label):
        return self.is_admin and self.login_active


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