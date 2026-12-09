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
import re
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Literal, Optional

import anthropic
from pydantic import BaseModel

RAIZ = Path(__file__).resolve().parent.parent
ROTULO = "impacto-dados"
TITULOS = {
    "estrutura": "mudança de estrutura",
    "valor": "mudança de valor",
    "convencao": "fora da convenção de Dados",
}


class Exemplo(BaseModel):
    antes: str
    depois: str


class Mudanca(BaseModel):
    tabela: str
    coluna: Optional[str]
    tipo: Literal["estrutura", "valor", "convencao"]
    descricao: str
    trecho: str
    exemplo: Optional[Exemplo]


class Analise(BaseModel):
    mudancas: list[Mudanca]
    contexto: str


def gh(*args: str) -> str:
    return subprocess.run(
        ["gh", *args], check=True, capture_output=True, text=True, cwd=RAIZ
    ).stdout


def referencia(mapa: dict) -> str:
    """Convenções de Dados e tipos das colunas já copiadas, para o Claude comparar."""
    tipos = {
        nome: tabela["tipos"]
        for nome, tabela in mapa["tabelas"].items()
        if tabela and tabela.get("tipos")
    }
    return (
        "<convencoes>\n" + "\n".join(mapa.get("convencoes", [])) + "\n</convencoes>\n"
        f"<tipos_das_colunas_copiadas>{json.dumps(tipos, ensure_ascii=False)}"
        "</tipos_das_colunas_copiadas>\n"
    )


def analisar(diff: str, titulo: str, descricao: str, task: str, mapa: dict) -> Analise:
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
                    f"<task_monday>{task}</task_monday>\n"
                    f"{referencia(mapa)}"
                    f"<diff>\n{diff}\n</diff>"
                ),
            }
        ],
        output_format=Analise,
    )
    if resposta.stop_reason != "end_turn" or resposta.parsed_output is None:
        sys.exit(f"O Claude não devolveu a análise (stop_reason={resposta.stop_reason}).")
    return resposta.parsed_output


def link_monday(descricao: str) -> str:
    achado = re.search(r"https://[\w.-]*monday\.com/[^\s)>\]]+", descricao or "")
    return achado.group(0) if achado else ""


def task_monday(link: str) -> str:
    """Nome, colunas e últimas atualizações da task, quando há MONDAY_TOKEN."""
    token = os.environ.get("MONDAY_TOKEN")
    item = re.search(r"/pulses/(\d+)", link)
    if not token or not item:
        return ""
    consulta = (
        "query { items(ids: [%s]) { name column_values { id text } "
        "updates(limit: 5) { text_body } } }" % item.group(1)
    )
    requisicao = urllib.request.Request(
        "https://api.monday.com/v2",
        data=json.dumps({"query": consulta}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": token},
    )
    with urllib.request.urlopen(requisicao, timeout=30) as resposta:
        return resposta.read().decode("utf-8")


def copiadas(analise: Analise, mapa: dict) -> list[tuple[Mudanca, dict]]:
    """Só as mudanças em tabela que o mapa diz ser copiada para a bronze."""
    return [
        (m, mapa["tabelas"][m.tabela])
        for m in analise.mudancas
        if mapa["tabelas"].get(m.tabela)
    ]


def alvo(m: Mudanca) -> str:
    return f"{m.tabela}.{m.coluna}" if m.coluna else m.tabela


def marcacao_slack(mapa: dict) -> str:
    """Menção ao grupo de Dados no Slack. Só notifica quando o mapa traz o ID do grupo."""
    if mapa.get("slack_grupo_id"):
        return f"<!subteam^{mapa['slack_grupo_id']}>"
    return f"`@{mapa['slack_grupo']}`"


def organograma(m: Mudanca, t: dict, mapa: dict) -> list[str]:
    """Desenho do caminho da mudança, da tabela da app até os dashboards, lido do mapa."""
    linhas = [
        "```mermaid",
        "flowchart TD",
        f'  app["{mapa["app"]}: {alvo(m)}<br/>{TITULOS[m.tipo]}"]:::muda',
        f'  bronze["{t["bronze"]}<br/>bronze: cópia da tabela da app"]',
        "  app --> bronze",
    ]
    anterior = "bronze"
    for camada, titulo in (("silver", "Silver"), ("gold", "Gold"), ("dashboards", "Dashboards")):
        if not t[camada]:
            continue
        linhas.append(f'  subgraph {camada}["{titulo}"]')
        linhas += [f'    {camada}{i}["{nome}"]' for i, nome in enumerate(t[camada])]
        linhas += ["  end", f"  {anterior} --> {camada}"]
        anterior = camada
    linhas += ["  classDef muda stroke:#D93F0B,stroke-width:3px", "```"]
    return linhas


def exemplo(m: Mudanca) -> list[str]:
    """Um registro antes e depois da PR, quando o Claude conseguiu montar um a partir do diff."""
    if not m.exemplo:
        return []
    return [
        "**Exemplo**",
        "",
        "| Antes da PR | Depois da PR |",
        "| --- | --- |",
        f"| {m.exemplo.antes} | {m.exemplo.depois} |",
        "",
    ]


def comentario(achados: list[tuple[Mudanca, dict]], contexto: str, mapa: dict, task: str) -> str:
    linhas = [
        "## Esta PR muda dados copiados para o datahub",
        "",
        "### Contexto",
        "",
        contexto,
        "",
        f"- **Task:** {f'[Monday]({task})' if task else 'a PR não traz o link da task do Monday'}",
        f"- **Review de Dados:** `@{mapa['slack_grupo']}`, avisado no Slack",
        "",
    ]
    for m, t in achados:
        linhas += [
            f"### `{alvo(m)}`: {TITULOS[m.tipo]}",
            "",
            m.descricao,
            "",
            *exemplo(m),
            "**Caminho da mudança**",
            "",
            *organograma(m, t, mapa),
            "",
            f"- **Onde no diff:** {m.trecho}",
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


def mensagem_slack(achados: list[tuple[Mudanca, dict]], contexto: str, mapa: dict, pr: dict, task: str) -> str:
    linhas = [
        f":warning: *Mudança em tabela copiada para a bronze* ({mapa['app']}, squad {mapa['squad']})",
        f"<{pr['url']}|PR #{pr['number']}: {pr['title']}>",
        f"*Contexto:* {contexto}",
        f"*Task:* {f'<{task}|Monday>' if task else 'sem link na PR'} · *Review:* {marcacao_slack(mapa)}",
    ]
    for m, t in achados:
        afetados = [t["bronze"], *t["silver"], *t["gold"], *t["dashboards"]]
        linhas += [
            f"• `{alvo(m)}` ({TITULOS[m.tipo]}): {m.descricao}",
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


def pedir_review(pr: str, time: str) -> None:
    """Pede review ao time de Dados. Só funciona em repositório da org do time."""
    try:
        gh("pr", "edit", pr, "--add-reviewer", time)
    except subprocess.CalledProcessError as erro:
        print(f"Não foi possível pedir review a {time}: {erro.stderr.strip()}")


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

    task = link_monday(pr["body"])
    if args.analise:
        analise = Analise.model_validate_json(Path(args.analise).read_text(encoding="utf-8"))
    else:
        analise = analisar(diff, pr["title"], pr["body"], task_monday(task), mapa)
    achados = copiadas(analise, mapa)
    if not achados:
        print("Nenhuma mudança em tabela copiada para a bronze: nada a avisar.")
        return

    texto_pr = comentario(achados, analise.contexto, mapa, task)
    texto_slack = mensagem_slack(achados, analise.contexto, mapa, pr, task)
    if args.dry_run:
        print(texto_pr, "\n\n--- Slack ---\n", texto_slack, sep="")
        return

    if args.so_slack:
        enviar_slack(texto_slack)
        return

    gh("label", "create", ROTULO, "--force", "--color", "D93F0B",
       "--description", "Muda tabela copiada para o datahub")
    gh("pr", "edit", args.pr, "--add-label", ROTULO)
    gh("pr", "comment", args.pr, "--edit-last", "--create-if-none", "--body", texto_pr)
    if mapa.get("github_time_revisor"):
        pedir_review(args.pr, mapa["github_time_revisor"])
    enviar_slack(texto_slack)
    print("Comentário publicado na PR.")


if __name__ == "__main__":
    main()
