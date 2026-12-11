"""Makes the list of tables available to every page (used by the navbar)."""

from django.urls import reverse

from .tables import TABLES


def navigation(request):
    """Links to every table's list page, for the 'Data' menu."""
    return {
        "table_links": [
            {"title": table.title, "url": reverse(f"{table.name}_list")} for table in TABLES
        ],
    }
