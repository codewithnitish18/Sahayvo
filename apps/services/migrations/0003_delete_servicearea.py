# Generated manually to drop legacy ServiceArea after CustomUser.locality migration

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("services", "0002_city_locality"),
        ("accounts", "0002_alter_customuser_locality"),
    ]

    operations = [
        migrations.DeleteModel(
            name="ServiceArea",
        ),
    ]
