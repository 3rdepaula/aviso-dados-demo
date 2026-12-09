"""Rede de proteção: avisa quando uma coluna copiada recebe um valor desconhecido
ou deixa de ser preenchida. Pega o que não passa por PR (ajuste direto no banco,
tela de admin, dado digitado).

Na demo os dois lados são arquivos. Na solução real, `--atual` é o resultado de
uma consulta à bronze depois de cada cópia.

Uso:
    python scripts/monitor_valores.py --conhecidos demo/valores_conhecidos.json --atual demo/valores_hoje.json
"""

import argparse
import json
from pathlib import Path

from aviso_dados import RAIZ, enviar_slack


def alertas(conhecidos: dict, atual: dict) -> list[str]:
    linhas = []
    for tabela, colunas in conhecidos.items():
        for coluna, regra in colunas.items():
            medido = atual.get(tabela, {}).get(coluna)
            if medido is None:
                linhas.append(f"• `{tabela}.{coluna}`: a coluna não veio na cópia de hoje.")
                continue
            novos = sorted(set(medido["valores"]) - set(regra["valores"]))
            for valor in novos:
                linhas.append(
                    f"• `{tabela}.{coluna}`: valor novo '{valor}' em "
                    f"{medido['valores'][valor]} linhas. Conhecidos: {', '.join(regra['valores'])}."
                )
            preenchimento = 1 - medido["nulos"] / medido["linhas"]
            if preenchimento < regra["preenchimento_minimo"]:
                linhas.append(
                    f"• `{tabela}.{coluna}`: preenchimento caiu para {preenchimento:.0%} "
                    f"(mínimo esperado {regra['preenchimento_minimo']:.0%})."
                )
    return linhas


def dependentes(tabela_bronze: str, mapa: dict) -> str:
    for tabela in mapa["tabelas"].values():
        if tabela and tabela["bronze"] == tabela_bronze:
            return ", ".join([*tabela["silver"], *tabela["gold"], *tabela["dashboards"]])
    return ""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--conhecidos", required=True)
    parser.add_argument("--atual", required=True)
    args = parser.parse_args()

    conhecidos = json.loads(Path(args.conhecidos).read_text(encoding="utf-8"))
    atual = json.loads(Path(args.atual).read_text(encoding="utf-8"))
    mapa = json.loads((RAIZ / "mapa.json").read_text(encoding="utf-8"))

    linhas = alertas(conhecidos, atual)
    if not linhas:
        print("Nenhum valor novo nem queda de preenchimento.")
        return
    afetados = sorted({d for t in conhecidos if (d := dependentes(t, mapa))})
    texto = "\n".join(
        [
            ":rotating_light: *Valor inesperado em tabela copiada de app* (sem PR que explique)",
            *linhas,
            f"Dependem dessas tabelas: {'; '.join(afetados)}",
        ]
    )
    print(texto)
    enviar_slack(texto)


if __name__ == "__main__":
    main()
