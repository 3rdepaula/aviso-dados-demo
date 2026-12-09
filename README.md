# aviso-dados-demo

Demonstração: quando uma PR de uma app muda a estrutura ou os valores de uma tabela copiada para a bronze, o time de Dados fica sabendo na própria PR e num canal do Slack, com as tabelas e os dashboards atingidos.

Tudo aqui é fictício: a app `loja`, as tabelas e o `mapa.json`.

## Como funciona

1. Alguém abre uma PR.
2. O workflow `.github/workflows/aviso-dados.yml` roda `scripts/aviso_dados.py`.
3. O script envia ao Claude o diff, o título e a descrição da PR, com a instrução de `scripts/prompt.md`. O Claude devolve as mudanças de estrutura e de valor que encontrou.
4. O script confere no `mapa.json` quais dessas tabelas são copiadas e o que depende delas. Essa decisão é do mapa, não do Claude.
5. Se alguma é copiada, o script põe o rótulo `impacto-dados` na PR, comenta o impacto e manda a mensagem ao Slack. Todo comentário traz, para cada mudança, um exemplo de antes e depois (montado pelo Claude a partir do diff) e um desenho do caminho da mudança, da tabela da app até os dashboards (montado a partir do mapa). Se nenhuma é, não faz nada.

A regra em `CLAUDE.md` leva o mesmo aviso para o modo plan do Claude Code, antes de existir código.

## Preparar

1. Crie o repositório no GitHub (privado) e envie as branches:

   ```bash
   git remote add origin <url do repositório>
   git push -u origin main demo/estrutura demo/valor demo/cnpj demo/sem-impacto
   ```

2. Cadastre os secrets em Settings → Secrets and variables → Actions:
   - `ANTHROPIC_API_KEY`: chave da API da Anthropic;
   - `SLACK_WEBHOOK_URL`: webhook de entrada do Slack apontando para o canal de teste. Sem ele, a PR é comentada e o Slack é pulado.

## Demo

Abra as PRs, uma por vez, e espere o comentário aparecer:

```bash
gh pr create --base main --head demo/estrutura   --fill
gh pr create --base main --head demo/valor       --fill
gh pr create --base main --head demo/cnpj         --fill
gh pr create --base main --head demo/sem-impacto --fill
```

| Branch | O que a PR faz | O que deve acontecer |
|---|---|---|
| `demo/estrutura` | Renomeia `pedido.valor_total` por migration | Aviso de mudança de estrutura |
| `demo/valor` | Passa a gravar um valor novo em `pedido.tipo_acesso`, sem migration | Aviso de mudança de valor, citando o dashboard que tem de-para fixo |
| `demo/cnpj` | Cria `pedido.cnpj_loja` como número, quando `lojista.cnpj` é texto | Aviso de coluna fora da convenção de Dados |
| `demo/sem-impacto` | Cria coluna em `carrinho`, que não é copiada | Nenhum aviso |

Para repetir a demo, feche e reabra a PR.

## O que a PR não mostra

Duas coisas não passam por PR nenhuma, e cada uma tem sua peça:

- **Valor alterado fora do código** (ajuste direto no banco, tela de admin, dado digitado): `scripts/monitor_valores.py` compara os valores de hoje com os conhecidos e avisa valor novo e queda de preenchimento.

  ```bash
  python scripts/monitor_valores.py --conhecidos demo/valores_conhecidos.json --atual demo/valores_hoje.json
  ```

- **Divergência que já existe** (CNPJ texto numa tabela e número em outra): `consultas/colunas_divergentes.sql` lista, no Unity Catalog, os tipos de todas as colunas de CNPJ e CPF.

As convenções que o aviso da PR confere ficam em `convencoes`, no `mapa.json`.

## Rodar sem o GitHub Actions

Com a PR aberta e o `gh` autenticado:

```bash
pip install -r scripts/requirements.txt
export ANTHROPIC_API_KEY=...
python scripts/aviso_dados.py --pr 2 --dry-run   # só imprime
python scripts/aviso_dados.py --pr 2             # comenta e avisa o Slack
```

## O que muda na solução de verdade

- O `mapa.json` deixa de existir: o CI consulta o lineage do Unity Catalog e o Inventário de Aplicações.
- A etapa vai para o workflow reutilizável da org, em vez de ficar em cada repositório.
- A regra do `CLAUDE.md` é distribuída pelo guildhall.
