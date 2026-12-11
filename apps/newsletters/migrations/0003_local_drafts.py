from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("newsletters", "0002_alter_weeklyreport_options_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="weeklyreport",
            name="publication_url",
            field=models.URLField(
                blank=True, default="", verbose_name="URL da publicação anterior"
            ),
        ),
    ]
