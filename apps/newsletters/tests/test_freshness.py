from datetime import date, timedelta
from io import StringIO
from unittest.mock import Mock

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.ingestion.models import IngestionCheckpoint, IngestionRun
from apps.newsletters.freshness import coverage_complete, source_coverage
from apps.newsletters.models import WeeklyReport

pytestmark = pytest.mark.django_db


def checkpoints():
    for house in ("camara", "senado"):
        run = IngestionRun.objects.create(
            house=house,
            window_start=date(2026, 9, 1),
            window_end=timezone.localdate(),
            status="success",
        )
        IngestionCheckpoint.objects.create(
            house=house,
            covered_since=date(2026, 9, 1),
            covered_until=timezone.now(),
            baseline_complete=True,
            active_run=run,
        )


def test_fresh_database_report_uses_no_source_or_ai_calls(monkeypatch):
    checkpoints()
    forbidden = Mock(side_effect=AssertionError("Unexpected external collection/AI"))
    monkeypatch.setattr(
        "apps.newsletters.management.commands.weekly_newsletter.refresh_batch", forbidden
    )
    monkeypatch.setattr("apps.propositions.quiteria.get_classifier", forbidden)
    call_command(
        "weekly_newsletter",
        start_date=date(2026, 9, 29),
        end_date=date(2026, 10, 5),
        stdout=StringIO(),
    )
    report = WeeklyReport.objects.get()
    assert report.is_complete and report.collection["mode"] == "database"
    forbidden.assert_not_called()


def test_stale_or_missing_baseline_is_visible_in_local_draft():
    checkpoints()
    IngestionCheckpoint.objects.filter(house="senado").update(
        baseline_complete=False, covered_until=timezone.now() - timedelta(days=2)
    )
    args = {
        "start_date": date(2026, 9, 29),
        "end_date": date(2026, 10, 5),
        "stdout": StringIO(),
    }
    call_command("weekly_newsletter", **args)
    report = WeeklyReport.objects.get()
    assert "Coleta incompleta" in report.markdown
    assert report.status == WeeklyReport.Status.READY
    assert report.is_complete is False


def test_incomplete_current_run_blocks_even_with_previous_recent_watermark():
    checkpoints()
    IngestionRun.objects.create(
        house="camara",
        window_start=date(2026, 10, 5),
        window_end=date(2026, 10, 7),
        status="failed",
        error_count=1,
    )
    coverage = source_coverage(date(2026, 9, 29), date(2026, 10, 7))
    assert not coverage_complete(coverage)
    assert "daily_run_incomplete" in coverage["discovery"]["camara"]["reasons"]
