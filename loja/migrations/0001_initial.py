from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Lojista",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("cnpj", models.CharField(max_length=14, unique=True)),
                ("razao_social", models.CharField(max_length=120)),
            ],
            options={"db_table": "lojista"},
        ),
        migrations.CreateModel(
            name="Pedido",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("numero", models.CharField(max_length=20, unique=True)),
                ("tipo_acesso", models.CharField(max_length=40)),
                ("status", models.CharField(default="criado", max_length=20)),
                ("valor_total", models.DecimalField(decimal_places=2, max_digits=12)),
                ("criado_em", models.DateTimeField(auto_now_add=True)),
            ],
            options={"db_table": "pedido"},
        ),
        migrations.CreateModel(
            name="Carrinho",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("cliente_id", models.IntegerField()),
                ("atualizado_em", models.DateTimeField(auto_now=True)),
            ],
            options={"db_table": "carrinho"},
        ),
    ]
