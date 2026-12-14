from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cms", "0004_footer_social_links_and_funders"),
    ]

    operations = [
        migrations.AddField(
            model_name="footeralertspage",
            name="terms_label",
            field=models.CharField(
                default="TERMOS DE USO", max_length=80, verbose_name="Rótulo dos termos de uso"
            ),
        ),
        migrations.AddField(
            model_name="footeralertspage",
            name="terms_url",
            field=models.URLField(
                blank=True,
                default=(
                    "https://azmina.com.br/wp-content/uploads/2026/12/"
                    "Termos-de-uso-dos-Sites-Dez-de-2026-Instituto-AzMina-1.pdf"
                    "?utm_source=elasnocongresso&utm_medium=site&utm_campaign=atualizacao2026"
                ),
                help_text="Use uma URL externa https://. Deixe vazio para ocultar o link.",
                max_length=500,
                verbose_name="Link dos termos de uso",
            ),
        ),
    ]
