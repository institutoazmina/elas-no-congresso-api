from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import path
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from .models import WeeklyReport


@admin.register(WeeklyReport)
class WeeklyReportAdmin(ModelAdmin):
    list_display = ["title", "status", "is_complete", "exports"]
    list_filter = ["status", "is_complete"]
    readonly_fields = [field.name for field in WeeklyReport._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_urls(self):
        return [
            path(
                "<int:report_id>/export/<str:kind>/",
                self.admin_site.admin_view(self.export_report),
                name="newsletters_weeklyreport_export",
            )
        ] + super().get_urls()

    def export_report(self, request, report_id, kind):
        report = get_object_or_404(WeeklyReport, pk=report_id)
        if not self.has_view_permission(request, report):
            raise PermissionDenied
        if kind not in {"markdown", "html"}:
            from django.http import Http404

            raise Http404
        suffix = "md" if kind == "markdown" else "html"
        response = HttpResponse(
            getattr(report, kind),
            content_type="text/plain; charset=utf-8"
            if kind == "markdown"
            else "text/html; charset=utf-8",
        )
        response["Content-Disposition"] = (
            f'attachment; filename="radar-{report.week_start}.{suffix}"'
        )
        return response

    @admin.display(description="Exportar")
    def exports(self, obj):
        from django.urls import reverse

        return format_html(
            '<a href="{}">Markdown</a> · <a href="{}">HTML</a>',
            reverse("admin:newsletters_weeklyreport_export", args=[obj.pk, "markdown"]),
            reverse("admin:newsletters_weeklyreport_export", args=[obj.pk, "html"]),
        )
