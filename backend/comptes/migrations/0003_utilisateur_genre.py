import django.db.models
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("comptes", "0002_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="utilisateur",
            name="genre",
            field=django.db.models.CharField(
                blank=True,
                choices=[
                    ("femme", "Femme"),
                    ("homme", "Homme"),
                    ("autre", "Autre"),
                    ("non_renseigne", "Je ne souhaite pas répondre"),
                ],
                max_length=20,
            ),
        ),
    ]
