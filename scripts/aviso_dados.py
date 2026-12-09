"""Avisa o time de Dados quando uma PR muda uma tabela copiada para o datahub.

O Claude lê o diff e aponta as mudanças de estrutura e de valor. A decisão
"esta tabela é copiada?" e a lista do que depende dela vêm do mapa.json, não
do Claude.

Uso:
    python scripts/aviso_dados.py --pr 2             # comenta na PR e avisa o Slack
    python scripts/aviso_dados.py --pr 2 --dry-run   # só imprime
"""

import argparse
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Literal, Optional

import anthropic
from pydantic import BaseModel

RAIZ = Path(__file__).resolve().parent.parent
ROTULO = "impacto-dados"


class Mudanca(BaseModel):
    tabela: str
    coluna: Optional[str]
    tipo: Literal["estrutura", "valor"]
    descricao: str
    trecho: str


class Analise(BaseModel):
    mudancas: list[Mudanca]
    motivo: str


def gh(*args: str) -> str:
    return subprocess.run(
        ["gh", *args], check=True, capture_output=True, text=True, cwd=RAIZ
    ).stdout


def analisar(diff: str, titulo: str, descricao: str) -> Analise:
    resposta = anthropic.Anthropic().messages.parse(
        model="claude-opus-5-5",
        max_tokens=16000,
        system=(RAIZ / "scripts" / "prompt.md").read_text(encoding="utf-8"),
        messages=[
            {
                "role": "user",
                "content": (
                    f"<titulo>{titulo}</titulo>\n"
                    f"<descricao>{descricao}</descricao>\n"
                    f"<diff>\n{diff}\n</diff>"
                ),
            }
        ],
        output_format=Analise,
    )
    if resposta.stop_reason != "end_turn" or resposta.parsed_output is None:
        sys.exit(f"O Claude não devolveu a análise (stop_reason={resposta.stop_reason}).")
    return resposta.parsed_output


def copiadas(analise: Analise, mapa: dict) -> list[tuple[Mudanca, dict]]:
    """Só as mudanças em tabela que o mapa diz ser copiada para a bronze."""
    return [
        (m, mapa["tabelas"][m.tabela])
        for m in analise.mudancas
        if mapa["tabelas"].get(m.tabela)
    ]


def alvo(m: Mudanca) -> str:
    return f"{m.tabela}.{m.coluna}" if m.coluna else m.tabela


def comentario(achados: list[tuple[Mudanca, dict]], motivo: str, mapa: dict) -> str:
    linhas = [
        "## Esta PR muda dados copiados para o datahub",
        "",
        f"**Por quê:** {motivo}",
        "",
    ]
    for m, t in achados:
        linhas += [
            f"### `{alvo(m)}`: mudança de {m.tipo}",
            "",
            m.descricao,
            "",
            f"- **Onde no diff:** {m.trecho}",
            f"- **Bronze:** `{t['bronze']}`",
            f"- **Silver:** {', '.join(f'`{x}`' for x in t['silver']) or 'nenhuma'}",
            f"- **Gold:** {', '.join(f'`{x}`' for x in t['gold']) or 'nenhuma'}",
            f"- **Dashboards:** {', '.join(t['dashboards']) or 'nenhum'}",
            f"- **Responsável em Dados:** {t['responsavel_dados']}",
        ]
        uso = t.get("colunas", {}).get(m.coluna or "")
        if uso:
            linhas.append(f"- **Como a coluna é usada:** {uso}")
        linhas.append("")
    linhas.append(
        f"_Squad da app: {mapa['squad']}. Mudanças apontadas pelo Claude a partir do diff; "
        "tabelas e dependentes lidos do mapa._"
    )
    return "\n".join(linhas)


def mensagem_slack(achados: list[tuple[Mudanca, dict]], motivo: str, mapa: dict, pr: dict) -> str:
    linhas = [
        f":warning: *Mudança em tabela copiada para a bronze* ({mapa['app']}, squad {mapa['squad']})",
        f"<{pr['url']}|PR #{pr['number']}: {pr['title']}>",
        f"*Por quê:* {motivo}",
    ]
    for m, t in achados:
        afetados = [t["bronze"], *t["silver"], *t["gold"], *t["dashboards"]]
        linhas += [
            f"• `{alvo(m)}` ({m.tipo}): {m.descricao}",
            f"   Afeta: {', '.join(afetados)}",
            f"   Responsável em Dados: {t['responsavel_dados']}",
        ]
    return "\n".join(linhas)


def enviar_slack(texto: str) -> None:
    url = os.environ.get("SLACK_WEBHOOK_URL")
    if not url:
        print("SLACK_WEBHOOK_URL não definido: mensagem do Slack não enviada.")
        return
    requisicao = urllib.request.Request(
        url,
        data=json.dumps({"text": texto}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    urllib.request.urlopen(requisicao, timeout=30)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pr", required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--so-slack", action="store_true", help="envia só a mensagem do Slack; não mexe na PR"
    )
    parser.add_argument(
        "--analise",
        help="arquivo JSON com a análise já feita; pula a chamada à API do Claude",
    )
    args = parser.parse_args()

    mapa = json.loads((RAIZ / "mapa.json").read_text(encoding="utf-8"))
    pr = json.loads(gh("pr", "view", args.pr, "--json", "number,title,body,url"))
    diff = gh("pr", "diff", args.pr)

    if args.analise:
        analise = Analise.model_validate_json(Path(args.analise).read_text(encoding="utf-8"))
    else:
        analise = analisar(diff, pr["title"], pr["body"])
    achados = copiadas(analise, mapa)
    if not achados:
        print("Nenhuma mudança em tabela copiada para a bronze: nada a avisar.")
        return

    texto_pr = comentario(achados, analise.motivo, mapa)
    texto_slack = mensagem_slack(achados, analise.motivo, mapa, pr)
    if args.dry_run:
        print(texto_pr, "\n\n--- Slack ---\n", texto_slack, sep="")
        return

    if args.so_slack:
        enviar_slack(texto_slack)
        return

    gh("label", "create", ROTULO, "--force", "--color", "D93F0B",
       "--description", "Muda tabela copiada para o datahub")
    gh("pr", "edit", args.pr, "--add-label", ROTULO)
    gh("pr", "comment", args.pr, "--body", texto_pr)
    enviar_slack(texto_slack)
    print("Comentário publicado na PR.")


if __name__ == "__main__":
    main()
