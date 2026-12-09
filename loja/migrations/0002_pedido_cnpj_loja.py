from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("loja", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="pedido",
            name="cnpj_loja",
            field=models.BigIntegerField(null=True),
        ),
    ]
