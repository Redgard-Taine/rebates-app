from django.urls import path

from . import views
from .table_views import table_urls
from .tables import TABLES

urlpatterns = [
    path("", views.home, name="home"),
    path("register/", views.register, name="register"),
    path("logout/confirm/", views.logout_confirm, name="logout_confirm"),
    path("rebates/new/", views.job_create, name="job_create"),
    path("rebates/<int:job_id>/", views.job_detail, name="job_detail"),
    path("rebates/<int:job_id>/edit/", views.job_edit, name="job_edit"),
    path("rebates/<int:job_id>/approve/", views.job_approve, name="job_approve"),
    path("rebates/<int:job_id>/decline/", views.job_decline, name="job_decline"),
    path("rebates/<int:job_id>/delete/", views.job_delete, name="job_delete"),
]

# List, view, add, edit and delete pages for every other table
for table in TABLES:
    urlpatterns += table_urls(table)
