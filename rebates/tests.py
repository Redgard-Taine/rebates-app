"""Tests for the rebate workflow.

Run with:  python manage.py test
"""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from . import services
from .models import ADMIN_TYPE, REGULAR_TYPE, AuditLog, Customer, Job, JobType, Login

PASSWORD = "TestPass123!"


class RebateWorkflowTests(TestCase):
    """Create, approve, decline, edit and delete rebates through the real pages."""

    def setUp(self):
        self.regular = Login.objects.create_user(
            "regular@example.com", PASSWORD, login_name_first="Rita", login_name_last="Regular"
        )
        self.approver = Login.objects.create_user(
            "approver@example.com",
            PASSWORD,
            login_type_name=ADMIN_TYPE,
            login_name_first="Adam",
            login_name_last="Approver",
        )
        self.other_admin = Login.objects.create_user(
            "other@example.com",
            PASSWORD,
            login_type_name=ADMIN_TYPE,
            login_name_first="Olive",
            login_name_last="Other",
        )
        self.customer = Customer.objects.create(
            customer_name="Test Ltd",
            customer_address_line_1="1 Test Road",
            customer_town="Maidenhead",
            customer_postcode="SL6 1AA",
            customer_email="test@example.com",
            customer_vat_percent=Decimal("20.00"),
        )
        self.job_type = JobType.objects.create(job_type_name="Rebate")

    # --- helpers ---

    def form_data(self, approver, items=(("Volume rebate", "100.00"),), name="Test rebate"):
        """Build the POST data for the create/edit form."""
        data = {
            "job_name": name,
            "job_customer": self.customer.customer_id,
            "job_job_type": self.job_type.job_type_id,
            "approver": approver.login_id,
            "items-TOTAL_FORMS": str(len(items)),
            "items-INITIAL_FORMS": "0",
            "items-MIN_NUM_FORMS": "1",
            "items-MAX_NUM_FORMS": "1000",
        }
        for index, (item_name, price) in enumerate(items):
            data[f"items-{index}-item_name"] = item_name
            data[f"items-{index}-item_price"] = price
            data[f"items-{index}-item_note"] = ""
        return data

    def create_job_as(self, login, approver=None, items=(("Volume rebate", "100.00"),)):
        self.client.force_login(login)
        self.client.post(reverse("job_create"), self.form_data(approver or self.approver, items))
        return Job.objects.latest("job_id")

    # --- creating ---

    def test_regular_user_can_create_rebate_and_it_is_submitted(self):
        job = self.create_job_as(self.regular, items=(("A", "100.00"), ("B", "25.50")))
        self.assertEqual(job.job_step.step_name, services.SUBMITTED)
        self.assertEqual(job.job_price, Decimal("125.50"))
        self.assertEqual(services.current_approver(job), self.approver)
        self.assertTrue(
            AuditLog.objects.filter(
                audit_log_record_id=job.job_id, audit_log_change="create"
            ).exists()
        )

    def test_regular_user_cannot_be_chosen_as_approver(self):
        self.client.force_login(self.regular)
        response = self.client.post(reverse("job_create"), self.form_data(self.regular))
        self.assertEqual(Job.objects.count(), 0)
        self.assertIn("approver", response.context["form"].errors)

    def test_rebate_needs_at_least_one_item(self):
        self.client.force_login(self.regular)
        self.client.post(reverse("job_create"), self.form_data(self.approver, items=()))
        self.assertEqual(Job.objects.count(), 0)

    def test_item_price_must_be_positive(self):
        self.client.force_login(self.regular)
        self.client.post(
            reverse("job_create"), self.form_data(self.approver, items=(("Bad", "-5"),))
        )
        self.assertEqual(Job.objects.count(), 0)

    def test_admin_can_choose_themselves_as_approver(self):
        job = self.create_job_as(self.approver, approver=self.approver)
        self.assertEqual(services.current_approver(job), self.approver)

    # --- approving and declining ---

    def test_chosen_approver_can_approve(self):
        job = self.create_job_as(self.regular)
        self.client.force_login(self.approver)
        self.client.post(reverse("job_approve", args=[job.job_id]))
        job.refresh_from_db()
        self.assertEqual(job.job_step.step_name, services.APPROVED)

    def test_other_admin_cannot_approve(self):
        job = self.create_job_as(self.regular)
        self.client.force_login(self.other_admin)
        self.client.post(reverse("job_approve", args=[job.job_id]))
        job.refresh_from_db()
        self.assertEqual(job.job_step.step_name, services.SUBMITTED)

    def test_decline_needs_a_reason(self):
        job = self.create_job_as(self.regular)
        self.client.force_login(self.approver)
        self.client.post(reverse("job_decline", args=[job.job_id]), {"reason": ""})
        job.refresh_from_db()
        self.assertEqual(job.job_step.step_name, services.SUBMITTED)

        self.client.post(reverse("job_decline", args=[job.job_id]), {"reason": "Wrong amount"})
        job.refresh_from_db()
        self.assertEqual(job.job_step.step_name, services.REJECTED)

    # --- editing ---

    def test_declined_rebate_can_be_edited_and_goes_back_for_approval(self):
        job = self.create_job_as(self.regular)
        services.decline(job, self.approver, "Wrong amount")
        self.client.force_login(self.regular)
        item = job.items.get()
        data = self.form_data(self.approver, items=(("Volume rebate", "80.00"),))
        data["items-INITIAL_FORMS"] = "1"
        data["items-0-item_id"] = item.item_id
        self.client.post(reverse("job_edit", args=[job.job_id]), data)
        job.refresh_from_db()
        self.assertEqual(job.job_step.step_name, services.SUBMITTED)
        self.assertEqual(job.job_price, Decimal("80.00"))

    def test_approved_rebate_cannot_be_edited(self):
        job = self.create_job_as(self.regular)
        services.approve(job, self.approver)
        self.client.force_login(self.regular)
        response = self.client.get(reverse("job_edit", args=[job.job_id]))
        self.assertRedirects(response, reverse("job_detail", args=[job.job_id]))

    # --- deleting ---

    def test_regular_user_cannot_delete(self):
        job = self.create_job_as(self.regular)
        self.client.force_login(self.regular)
        self.client.post(reverse("job_delete", args=[job.job_id]))
        job.refresh_from_db()
        self.assertFalse(job.job_deleted)

    def test_admin_soft_delete_hides_rebate_but_keeps_data(self):
        job = self.create_job_as(self.regular)
        self.client.force_login(self.approver)
        self.client.post(reverse("job_delete", args=[job.job_id]))
        job.refresh_from_db()
        self.assertTrue(job.job_deleted)
        self.assertEqual(job.job_deleted_login, self.approver)
        self.assertNotIn(job, self.client.get(reverse("home")).context["jobs"])
        self.assertEqual(self.client.get(reverse("job_detail", args=[job.job_id])).status_code, 404)

    # --- access ---

    def test_logged_out_users_are_sent_to_login(self):
        response = self.client.get(reverse("home"))
        self.assertRedirects(response, f"{reverse('login')}?next=/")

    def test_new_registrations_are_regular(self):
        self.client.post(
            reverse("register"),
            {
                "login_name_first": "New",
                "login_name_last": "User",
                "login_email": "new@example.com",
                "password1": "Xy7!longpass",
                "password2": "Xy7!longpass",
            },
        )
        self.assertEqual(
            Login.objects.get(login_email="new@example.com").login_login_type.login_type_name,
            REGULAR_TYPE,
        )


class TablePageTests(TestCase):
    """Browse, add, edit and delete records on the other tables."""

    def setUp(self):
        self.regular = Login.objects.create_user(
            "regular@example.com", PASSWORD, login_name_first="Rita", login_name_last="Regular"
        )
        self.admin = Login.objects.create_user(
            "admin@example.com",
            PASSWORD,
            login_type_name=ADMIN_TYPE,
            login_name_first="Adam",
            login_name_last="Admin",
        )
        self.customer = Customer.objects.create(
            customer_name="Test Ltd",
            customer_address_line_1="1 Test Road",
            customer_town="Maidenhead",
            customer_postcode="SL6 1AA",
            customer_email="test@example.com",
            customer_vat_percent=Decimal("20.00"),
        )

    def customer_data(self, **changes):
        data = {
            "customer_name": "New Customer Ltd",
            "customer_address_line_1": "2 New Street",
            "customer_town": "Reading",
            "customer_postcode": "rg12bb",
            "customer_email": "new@example.com",
            "customer_vat_percent": "20",
        }
        data.update(changes)
        return data

    # --- browsing ---

    def test_regular_user_can_browse_every_table(self):
        self.client.force_login(self.regular)
        for name in [
            "customer",
            "jobtype",
            "step",
            "login",
            "logintype",
            "item",
            "approval",
            "auditlog",
        ]:
            response = self.client.get(reverse(f"{name}_list"))
            self.assertEqual(response.status_code, 200, name)

    # --- creating and validation ---

    def test_regular_user_can_add_customer_and_it_is_logged(self):
        self.client.force_login(self.regular)
        self.client.post(reverse("customer_create"), self.customer_data())
        customer = Customer.objects.get(customer_name="New Customer Ltd")
        self.assertEqual(customer.customer_postcode, "RG1 2BB")
        self.assertTrue(
            AuditLog.objects.filter(audit_log_table="customer", audit_log_change="create").exists()
        )

    def test_invalid_postcode_is_rejected(self):
        self.client.force_login(self.regular)
        response = self.client.post(
            reverse("customer_create"), self.customer_data(customer_postcode="12345")
        )
        self.assertIn("customer_postcode", response.context["form"].errors)

    def test_vat_over_100_is_rejected(self):
        self.client.force_login(self.regular)
        response = self.client.post(
            reverse("customer_create"), self.customer_data(customer_vat_percent="150")
        )
        self.assertIn("customer_vat_percent", response.context["form"].errors)

    def test_duplicate_customer_name_is_rejected(self):
        self.client.force_login(self.regular)
        response = self.client.post(
            reverse("customer_create"), self.customer_data(customer_name="test ltd")
        )
        self.assertIn("customer_name", response.context["form"].errors)

    def test_read_only_tables_cannot_be_added_to(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("approval_create"))
        self.assertRedirects(response, reverse("approval_list"))

    # --- editing ---

    def test_regular_user_can_edit_customer(self):
        self.client.force_login(self.regular)
        self.client.post(
            reverse("customer_edit", args=[self.customer.pk]),
            self.customer_data(customer_name="Renamed Ltd"),
        )
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.customer_name, "Renamed Ltd")

    def test_regular_user_cannot_edit_logins(self):
        self.client.force_login(self.regular)
        response = self.client.get(reverse("login_edit", args=[self.admin.pk]))
        self.assertRedirects(response, reverse("login_detail", args=[self.admin.pk]))

    # --- deleting (soft) ---

    def test_regular_user_cannot_delete_customer(self):
        self.client.force_login(self.regular)
        self.client.post(reverse("customer_delete", args=[self.customer.pk]))
        self.customer.refresh_from_db()
        self.assertTrue(self.customer.customer_active)

    def test_admin_soft_deletes_customer(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("customer_delete", args=[self.customer.pk]))
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.customer_active)
        self.assertEqual(
            self.client.get(reverse("customer_detail", args=[self.customer.pk])).status_code, 404
        )

    def test_workflow_step_cannot_be_deleted(self):
        step = services.get_step(services.APPROVED)
        self.client.force_login(self.admin)
        self.client.post(reverse("step_delete", args=[step.pk]))
        step.refresh_from_db()
        self.assertTrue(step.step_active)

    def test_admin_cannot_delete_own_login(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("login_delete", args=[self.admin.pk]))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.login_active)
