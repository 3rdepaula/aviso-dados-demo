from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("loja", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="carrinho",
            name="cupom",
            field=models.CharField(max_length=30, null=True),
        ),
    ]
