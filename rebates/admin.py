from django.contrib import admin

from .models import (
    Approval,
    AuditLog,
    Customer,
    Item,
    Job,
    JobType,
    Login,
    LoginType,
    Step,
)


@admin.register(Login)
class LoginAdmin(admin.ModelAdmin):
    """Show logins in the admin without exposing the password hash."""

    list_display = [
        "login_email",
        "login_name_first",
        "login_name_last",
        "login_login_type",
        "login_active",
    ]
    list_filter = ["login_login_type", "login_active"]
    exclude = ["password"]


admin.site.register([LoginType, Customer, JobType, Step, Job, Item, Approval, AuditLog])
