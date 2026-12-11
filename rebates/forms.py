from django import forms
from django.contrib.auth.password_validation import validate_password
from django.forms import inlineformset_factory

from .models import ADMIN_TYPE, Customer, Item, Job, JobType, Login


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


class JobForm(forms.ModelForm):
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
        # Bootstrap styling
        for name, field in self.fields.items():
            css = "form-select" if isinstance(field, forms.ModelChoiceField) else "form-control"
            field.widget.attrs["class"] = css


class ItemForm(forms.ModelForm):
    """One line on a rebate: what it is for, the price and any notes."""

    class Meta:
        model = Item
        fields = ["item_name", "item_price", "item_note"]
        labels = {"item_name": "Item", "item_price": "Price (£)", "item_note": "Note"}
        widgets = {
            "item_name": forms.TextInput(attrs={"class": "form-control"}),
            "item_price": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0.01"}),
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
