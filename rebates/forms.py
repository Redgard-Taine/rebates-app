import re

from django import forms
from django.contrib.auth.password_validation import validate_password
from django.forms import inlineformset_factory

from .models import ADMIN_TYPE, Customer, Item, Job, JobType, Login, Step
from .services import WORKFLOW_STEPS

# UK postcode format, e.g. SL6 1AA or RG12 5EE
UK_POSTCODE = re.compile(r"^[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}$")


class BootstrapFormMixin:
    """Adds Bootstrap CSS classes to every field, so forms look consistent."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs["class"] = "form-check-input"
            elif isinstance(widget, forms.Select):
                widget.attrs["class"] = "form-select"
            else:
                widget.attrs["class"] = "form-control"


class RegistrationForm(forms.ModelForm):
    """Sign-up form for a new Login. New sign-ups are always Regular users."""

    password1 = forms.CharField(label="Password", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirm password", widget=forms.PasswordInput)

    class Meta:
        model = Login
        fields = ["login_name_first", "login_name_last", "login_email"]
        labels = {
            "login_name_first": "First name",
            "login_name_last": "Last name",
            "login_email": "Email",
        }

    def clean_login_email(self):
        """Store emails in lower case so the same address can't register twice."""
        email = self.cleaned_data["login_email"].lower()
        if Login.objects.filter(login_email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        """Check both passwords match and are strong enough."""
        cleaned_data = super().clean()
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "The two passwords do not match.")
        if password1:
            try:
                validate_password(password1)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return cleaned_data

    def save(self, commit=True):
        """Create the Login as a Regular user with a securely stored password."""
        return Login.objects.create_user(
            login_email=self.cleaned_data["login_email"],
            password=self.cleaned_data["password1"],
            login_name_first=self.cleaned_data["login_name_first"],
            login_name_last=self.cleaned_data["login_name_last"],
        )


def admin_logins():
    """Active Admin logins: the only people who can be chosen as approvers."""
    return Login.objects.filter(
        login_login_type__login_type_name=ADMIN_TYPE, login_active=True
    ).order_by("login_name_first", "login_name_last")


class JobForm(BootstrapFormMixin, forms.ModelForm):
    """The main details of a rebate, plus who should approve it."""

    approver = forms.ModelChoiceField(
        queryset=Login.objects.none(),
        label="Approver",
        help_text="Only admins can approve rebates.",
    )

    class Meta:
        model = Job
        fields = ["job_name", "job_customer", "job_job_type"]
        labels = {
            "job_name": "Rebate name",
            "job_customer": "Customer",
            "job_job_type": "Job type",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only offer active customers, job types and admin approvers
        self.fields["job_customer"].queryset = Customer.objects.filter(customer_active=True)
        self.fields["job_job_type"].queryset = JobType.objects.filter(job_type_active=True)
        self.fields["approver"].queryset = admin_logins()


class ItemForm(forms.ModelForm):
    """One line on a rebate: what it is for, the price and any notes."""

    class Meta:
        model = Item
        fields = ["item_name", "item_price", "item_note"]
        labels = {"item_name": "Item", "item_price": "Price (£)", "item_note": "Note"}
        widgets = {
            "item_name": forms.TextInput(attrs={"class": "form-control"}),
            "item_price": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0.01"}
            ),
            "item_note": forms.TextInput(attrs={"class": "form-control"}),
        }


# A set of item forms linked to one job. At least one item is required.
ItemFormSet = inlineformset_factory(
    Job,
    Item,
    form=ItemForm,
    extra=1,
    min_num=1,
    validate_min=True,
    can_delete=True,
)


class DecisionForm(forms.Form):
    """Optional note when approving; required reason when declining (checked in services)."""

    reason = forms.CharField(
        required=False,
        max_length=255,
        label="Reason",
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),
    )


class CustomerForm(BootstrapFormMixin, forms.ModelForm):
    """Add or edit a customer."""

    class Meta:
        model = Customer
        fields = [
            "customer_name",
            "customer_address_line_1",
            "customer_address_line_2",
            "customer_address_line_3",
            "customer_town",
            "customer_postcode",
            "customer_email",
            "customer_vat_percent",
        ]
        labels = {
            "customer_name": "Name",
            "customer_address_line_1": "Address line 1",
            "customer_address_line_2": "Address line 2",
            "customer_address_line_3": "Address line 3",
            "customer_town": "Town",
            "customer_postcode": "Postcode",
            "customer_email": "Email",
            "customer_vat_percent": "VAT %",
        }

    def clean_customer_postcode(self):
        """Accept UK postcodes only, stored in upper case with one space."""
        postcode = self.cleaned_data["customer_postcode"].upper().strip()
        compact = postcode.replace(" ", "")
        if not UK_POSTCODE.match(postcode) and not UK_POSTCODE.match(compact):
            raise forms.ValidationError("Enter a valid UK postcode, e.g. SL6 1AA.")
        return f"{compact[:-3]} {compact[-3:]}"

    def clean_customer_name(self):
        """Stop two active customers having the same name."""
        name = self.cleaned_data["customer_name"].strip()
        duplicates = Customer.objects.filter(customer_name__iexact=name, customer_active=True)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("A customer with this name already exists.")
        return name


class JobTypeForm(BootstrapFormMixin, forms.ModelForm):
    """Add or edit a job type."""

    class Meta:
        model = JobType
        fields = ["job_type_name"]
        labels = {"job_type_name": "Job type name"}


class StepForm(BootstrapFormMixin, forms.ModelForm):
    """Add or edit a workflow step."""

    class Meta:
        model = Step
        fields = ["step_name"]
        labels = {"step_name": "Step name"}

    def clean_step_name(self):
        """The steps the workflow depends on cannot be renamed."""
        name = self.cleaned_data["step_name"].strip()
        if (
            self.instance.pk
            and self.instance.step_name in WORKFLOW_STEPS
            and name != self.instance.step_name
        ):
            raise forms.ValidationError(
                "This step is used by the approval workflow and cannot be renamed."
            )
        return name


class LoginEditForm(BootstrapFormMixin, forms.ModelForm):
    """Admins can change a login's name and login type."""

    class Meta:
        model = Login
        fields = ["login_name_first", "login_name_last", "login_login_type"]
        labels = {
            "login_name_first": "First name",
            "login_name_last": "Last name",
            "login_login_type": "Login type",
        }
