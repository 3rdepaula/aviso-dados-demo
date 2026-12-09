"""Regras de negócio que definem os valores gravados em `pedido`."""

TIPO_ACESSO_VAREJISTA = "Varejista"
TIPO_ACESSO_NAO_VAREJISTA = "Não varejista"


def definir_tipo_acesso(cliente) -> str:
    """Valor gravado em `pedido.tipo_acesso` quando o pedido é criado."""
    if cliente.eh_varejista:
        return TIPO_ACESSO_VAREJISTA
    return TIPO_ACESSO_NAO_VAREJISTA
