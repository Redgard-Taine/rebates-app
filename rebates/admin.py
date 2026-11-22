from django.contrib import admin

from .models import Approval, AuditLog, Customer, Item, Job, JobType, Step

admin.site.register([Customer, JobType, Step, Job, Item, Approval, AuditLog])