from django import forms
from django.contrib.auth.password_validation import validate_password

from .models import Login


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