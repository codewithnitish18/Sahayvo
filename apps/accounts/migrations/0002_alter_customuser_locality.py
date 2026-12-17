# Generated manually to repoint CustomUser.locality from ServiceArea to Locality

import django.db.models.deletion
from django.db import migrations, models


def clear_legacy_locality_refs(apps, schema_editor):
    CustomUser = apps.get_model("accounts", "CustomUser")
    CustomUser.objects.update(locality=None)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
        ("services", "0002_city_locality"),
    ]

    operations = [
        migrations.RunPython(clear_legacy_locality_refs, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="customuser",
            name="locality",
            field=models.ForeignKey(
                blank=True,
                help_text="Default locality used for service recommendations.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="residents",
                to="services.locality",
            ),
        ),
    ]
