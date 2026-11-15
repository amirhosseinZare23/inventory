from django.db import transaction

from apps.reports.models import ReportExport


def request_export(*, organization, user, report: str, filters: dict) -> ReportExport:
    """Store the request and start the background task after the transaction commits.

    The file is never built inside the HTTP request: large reports would make the request
    slow and could time out.
    """
    from apps.reports.tasks import generate_export

    export = ReportExport.objects.create(
        organization=organization, requested_by=user, report=report, filters=filters
    )
    transaction.on_commit(lambda: generate_export.delay(export.pk))
    return export
