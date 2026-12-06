from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("quality", "0003_grupo_especialista")]
    operations = [
        migrations.AddField(
            model_name="lotanalysis",
            name="explanation",
            field=models.JSONField(blank=True, default=dict, verbose_name="explicación"),
        ),
    ]
