from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.shortcuts import redirect, render

from .forms import RegistrationForm


@login_required
def home(request):
    """Display the home page (logged-in users only)."""
    return render(request, "rebates/home.html")


def register(request):
    """Create a new account and add it to the Regular group."""
    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            regular_group, _ = Group.objects.get_or_create(name="Regular")
            user.groups.add(regular_group)
            login(request, user)
            messages.success(request, "Your account has been created.")
            return redirect("home")
        messages.error(request, "Please correct the errors below.")
    else:
        form = RegistrationForm()
    return render(request, "rebates/register.html", {"form": form})


@login_required
def logout_confirm(request):
    """Ask the user to confirm before logging out."""
    return render(request, "rebates/logout_confirm.html")