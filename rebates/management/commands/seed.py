"""Fill every table with 10 or more made-up test records.

Run with:  python manage.py seed

Safe to run more than once: existing records are found and reused,
so it never creates duplicates.
"""

import os
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from rebates.models import (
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

# Password for every demo login. Set SEED_USER_PASSWORD on Render to change it.
DEMO_PASSWORD = os.environ.get("SEED_USER_PASSWORD", "DemoPass123!")

# (name, description)
LOGIN_TYPES = [
    ("Admin", "Full access: create, read, update, delete and approve"),
    ("Regular", "Create, read and update only"),
]

# (short name used below, first name, last name, login type)
# Each login's email is <short name>@example.com, e.g. demo_admin@example.com
USERS = [
    ("demo_admin", "Alex", "Morgan", "Admin"),
    ("sam_admin", "Sam", "Patel", "Admin"),
    ("demo_regular", "Jordan", "Lee", "Regular"),
    ("chris_regular", "Chris", "Walker", "Regular"),
    ("priya_regular", "Priya", "Shah", "Regular"),
    ("tom_regular", "Tom", "Evans", "Regular"),
    ("emma_regular", "Emma", "Clarke", "Regular"),
    ("ben_regular", "Ben", "Hughes", "Regular"),
    ("lucy_regular", "Lucy", "Turner", "Regular"),
    ("dan_regular", "Dan", "Brooks", "Regular"),
]

JOB_TYPES = [
    "Rebate",
    "Credit",
    "Refund",
    "Repair",
    "Installation",
    "Service",
    "Warranty Claim",
    "Return",
    "Maintenance",
    "Consultancy",
]

STEPS = [
    "Draft",
    "Submitted",
    "Under Review",
    "Approved",
    "Rejected",
    "Invoiced",
    "Paid",
    "On Hold",
    "Cancelled",
    "Closed",
]

# Made-up companies and addresses (not real customers)
CUSTOMERS = [
    ("Northgate Supplies Ltd", "12 Mill Lane", "Maidenhead", "SL6 1AA", "20.00"),
    ("Riverside Trading Co", "4 Wharf Road", "Reading", "RG1 2BB", "20.00"),
    ("Hillcrest Retail", "88 High Street", "Windsor", "SL4 3CC", "20.00"),
    ("Oakfield Services", "Unit 7, Oak Park", "Slough", "SL1 4DD", "20.00"),
    ("Brightwater Ltd", "23 Station Road", "Bracknell", "RG12 5EE", "20.00"),
    ("Kestrel Logistics", "Unit 2, Kestrel Way", "Wokingham", "RG40 6FF", "20.00"),
    ("Meadowbank Foods", "56 Meadow Close", "Henley-on-Thames", "RG9 7GG", "5.00"),
    ("Stonebridge Electrical", "9 Bridge Street", "Marlow", "SL7 8HH", "20.00"),
    ("Willow & Co", "31 Willow Walk", "Ascot", "SL5 9JJ", "20.00"),
    ("Harbour Office Supplies", "15 Harbour View", "Camberley", "GU15 1KK", "0.00"),
]

# (job name, customer index, job type, step, created by, [(item, price, note), ...])
JOBS = [
    (
        "Q3 volume rebate",
        0,
        "Rebate",
        "Draft",
        "demo_regular",
        [("Volume rebate - July", "120.00", ""), ("Volume rebate - August", "95.50", "")],
    ),
    (
        "Damaged stock credit",
        1,
        "Credit",
        "Submitted",
        "chris_regular",
        [("Damaged pallet", "340.00", "Photos on file"), ("Delivery charge", "25.00", "")],
    ),
    (
        "Annual loyalty rebate",
        2,
        "Rebate",
        "Under Review",
        "priya_regular",
        [
            ("Loyalty rebate 2026", "750.00", "Agreed at account review"),
            ("Bonus tier", "150.00", ""),
        ],
    ),
    (
        "Overcharge refund",
        3,
        "Refund",
        "Approved",
        "tom_regular",
        [("Invoice 4471 overcharge", "62.40", ""), ("Invoice 4480 overcharge", "18.20", "")],
    ),
    (
        "Promo rebate - spring",
        4,
        "Rebate",
        "Rejected",
        "emma_regular",
        [
            ("Spring promo rebate", "200.00", "Promo dates not met"),
            ("Display stand rebate", "45.00", ""),
        ],
    ),
    (
        "Faulty unit replacement",
        5,
        "Warranty Claim",
        "Invoiced",
        "ben_regular",
        [("Replacement unit", "410.00", "Serial ending 7731"), ("Courier", "15.00", "")],
    ),
    (
        "Q2 volume rebate",
        6,
        "Rebate",
        "Paid",
        "lucy_regular",
        [("Volume rebate - April", "88.00", ""), ("Volume rebate - May", "102.00", "")],
    ),
    (
        "Returned order credit",
        7,
        "Return",
        "On Hold",
        "dan_regular",
        [
            ("Returned cables", "56.75", "Awaiting stock check"),
            ("Restocking adjustment", "10.00", ""),
        ],
    ),
    (
        "Cancelled service refund",
        8,
        "Service",
        "Cancelled",
        "demo_regular",
        [
            ("Service visit refund", "130.00", "Visit cancelled by customer"),
            ("Parts refund", "40.00", ""),
        ],
    ),
    (
        "Year-end rebate",
        9,
        "Rebate",
        "Closed",
        "chris_regular",
        [("Year-end rebate 2025", "600.00", ""), ("Early payment bonus", "75.00", "")],
    ),
]

# (job name, approver, step decided, reason)
APPROVALS = [
    ("Overcharge refund", "demo_admin", "Approved", "Overcharge confirmed on invoices"),
    ("Promo rebate - spring", "sam_admin", "Rejected", "Promotion dates were not met"),
    ("Faulty unit replacement", "demo_admin", "Approved", "Fault confirmed by engineer"),
    ("Q2 volume rebate", "sam_admin", "Approved", "Volumes match sales report"),
    ("Year-end rebate", "demo_admin", "Approved", "Agreed in annual contract"),
    ("Annual loyalty rebate", "sam_admin", "Under Review", "Checking against account terms"),
    ("Returned order credit", "demo_admin", "On Hold", "Waiting for returned stock"),
    ("Cancelled service refund", "sam_admin", "Cancelled", "Customer withdrew request"),
    ("Damaged stock credit", "demo_admin", "Rejected", "Photos missing, please resubmit"),
    ("Damaged stock credit", "sam_admin", "Submitted", "Resubmitted with photos"),
]


class Command(BaseCommand):
    help = "Fill every table with 10 or more made-up test records."

    @transaction.atomic
    def handle(self, *args, **options):
        self.create_login_types()
        users = self.create_users()
        job_types = self.create_lookup(JobType, "job_type_name", JOB_TYPES)
        steps = self.create_lookup(Step, "step_name", STEPS)
        customers = self.create_customers()
        jobs = self.create_jobs(users, job_types, steps, customers)
        self.create_approvals(users, steps, jobs)
        self.stdout.write(self.style.SUCCESS("Seeding complete."))

    def create_login_types(self):
        """Create the two login types: Admin and Regular."""
        for name, description in LOGIN_TYPES:
            LoginType.objects.get_or_create(
                login_type_name=name,
                defaults={"login_type_description": description},
            )
        self.stdout.write(f"LoginType: {LoginType.objects.count()}")

    def create_users(self):
        """Create 10 logins, each with an Admin or Regular login type."""
        users = {}
        for short_name, first, last, login_type in USERS:
            email = f"{short_name}@example.com"
            user = Login.objects.filter(login_email=email).first()
            if user is None:
                # create_user stores the password securely (hashed)
                user = Login.objects.create_user(
                    login_email=email,
                    password=DEMO_PASSWORD,
                    login_type_name=login_type,
                    login_name_first=first,
                    login_name_last=last,
                )
            users[short_name] = user
        self.stdout.write(f"Logins: {len(users)}")
        return users

    def create_lookup(self, model, field, names):
        """Create simple name-only records, e.g. job types or steps."""
        records = {}
        for name in names:
            record, _ = model.objects.get_or_create(**{field: name})
            records[name] = record
        self.stdout.write(f"{model.__name__}: {len(records)}")
        return records

    def create_customers(self):
        """Create 10 made-up customers."""
        customers = []
        for name, line_1, town, postcode, vat in CUSTOMERS:
            customer, _ = Customer.objects.get_or_create(
                customer_name=name,
                defaults={
                    "customer_address_line_1": line_1,
                    "customer_town": town,
                    "customer_postcode": postcode,
                    "customer_email": f"accounts@{name.split()[0].lower()}.example.com",
                    "customer_vat_percent": Decimal(vat),
                },
            )
            customers.append(customer)
        self.stdout.write(f"Customers: {len(customers)}")
        return customers

    def create_jobs(self, users, job_types, steps, customers):
        """Create 10 jobs, each with 2 items, plus an audit log entry."""
        jobs = {}
        for name, cust_index, job_type, step, creator, items in JOBS:
            job, created = Job.objects.get_or_create(
                job_name=name,
                job_customer=customers[cust_index],
                defaults={
                    "job_job_type": job_types[job_type],
                    "job_step": steps[step],
                    "job_created_login": users[creator],
                },
            )
            if created:
                for item_name, price, note in items:
                    Item.objects.create(
                        item_job=job,
                        item_name=item_name,
                        item_price=Decimal(price),
                        item_note=note,
                    )
                # The job total is the sum of its items
                job.job_price = sum(item.item_price for item in job.items.all())
                job.save()
                AuditLog.objects.create(
                    audit_log_login=users[creator],
                    audit_log_change="create",
                    audit_log_table="job",
                    audit_log_record_id=job.job_id,
                    audit_log_details=f"Seeded job '{job.job_name}'",
                )
            jobs[name] = job
        self.stdout.write(f"Jobs: {len(jobs)}, items: {Item.objects.count()}")
        return jobs

    def create_approvals(self, users, steps, jobs):
        """Create 10 approval decisions across the jobs."""
        for job_name, approver, step, reason in APPROVALS:
            Approval.objects.get_or_create(
                approval_job=jobs[job_name],
                approval_step=steps[step],
                approval_login=users[approver],
                defaults={"approval_reason": reason},
            )
        self.stdout.write(f"Approvals: {Approval.objects.count()}")
