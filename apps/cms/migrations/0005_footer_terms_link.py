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
                default="Termos de Uso", max_length=80, verbose_name="Rótulo dos termos de uso"
            ),
        ),
        migrations.AddField(
            model_name="footeralertspage",
            name="terms_url",
            field=models.URLField(
                blank=True,
                default="",
                help_text="Use uma URL externa https://. O link só aparece quando preenchido.",
                max_length=500,
                verbose_name="Link dos termos de uso",
            ),
        ),
    ]
