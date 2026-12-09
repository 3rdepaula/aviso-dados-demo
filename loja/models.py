from django.db import models

from loja.regras import definir_tipo_acesso


class Pedido(models.Model):
    numero = models.CharField(max_length=20, unique=True)
    tipo_acesso = models.CharField(max_length=40)
    status = models.CharField(max_length=20, default="criado")
    valor_bruto = models.DecimalField(max_digits=12, decimal_places=2)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pedido"

    @classmethod
    def criar(cls, cliente, numero, valor_bruto):
        return cls.objects.create(
            numero=numero,
            tipo_acesso=definir_tipo_acesso(cliente),
            valor_bruto=valor_bruto,
        )


class Carrinho(models.Model):
    cliente_id = models.IntegerField()
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "carrinho"
