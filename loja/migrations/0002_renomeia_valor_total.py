from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("loja", "0001_initial")]

    operations = [
        migrations.RenameField(
            model_name="pedido",
            old_name="valor_total",
            new_name="valor_bruto",
        ),
    ]
