from datetime import timedelta

from django.db import transaction

from .models import WeeklyReport
from .report import build_snapshot, render


def get_report(start, end):
    report = WeeklyReport.objects.get_or_create(
        publication_url="",
        week_start=start,
        defaults={
            "week_end": end,
            "title": f"Elas no Congresso — Radar {start:%d/%m/%Y} a {end - timedelta(days=1):%d/%m/%Y}",
        },
    )[0]
    if report.week_end != end:
        raise ValueError(
            f"Relatório {report.pk} já usa este início com outra data final; "
            "usar --report-id para consultar o período original."
        )
    return report


def freeze_report(report_id, complete):
    with transaction.atomic():
        report = WeeklyReport.objects.select_for_update().get(pk=report_id)
        if report.status != WeeklyReport.Status.COLLECTING:
            return report
        report.snapshot = build_snapshot(report.week_start, report.week_end)
        report.is_complete = complete
        report.markdown, report.html = render(report.snapshot, complete)
        report.status = WeeklyReport.Status.READY
        report.save()
        return report
