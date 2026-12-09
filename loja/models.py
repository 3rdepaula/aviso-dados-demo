from django.db import models

from loja.regras import definir_tipo_acesso


class Lojista(models.Model):
    cnpj = models.CharField(max_length=14, unique=True)
    razao_social = models.CharField(max_length=120)

    class Meta:
        db_table = "lojista"


class Pedido(models.Model):
    numero = models.CharField(max_length=20, unique=True)
    tipo_acesso = models.CharField(max_length=40)
    status = models.CharField(max_length=20, default="criado")
    cnpj_loja = models.BigIntegerField(null=True)
    valor_total = models.DecimalField(max_digits=12, decimal_places=2)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pedido"

    @classmethod
    def criar(cls, cliente, numero, valor_total):
        return cls.objects.create(
            numero=numero,
            tipo_acesso=definir_tipo_acesso(cliente),
            valor_total=valor_total,
        )


class Carrinho(models.Model):
    cliente_id = models.IntegerField()
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "carrinho"
