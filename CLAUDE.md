# Tabelas copiadas para o datahub

O time de Dados copia tabelas deste banco para a camada bronze, e relatórios dependem delas. `mapa.json` diz quais tabelas são copiadas e o que depende de cada uma.

Ao planejar ou fazer uma mudança que altere o que é gravado numa tabela, leia `mapa.json` antes de fechar o plano. Conta como mudança:

- de estrutura: migration, coluna ou tabela criada, removida, renomeada ou com tipo trocado;
- de valor: valor novo num campo de status ou tipo, constante ou regra que passa a gravar o campo de outro jeito, campo que deixa de ser preenchido, unidade que muda, migration de dados.

Se a tabela estiver no mapa com dependentes, escreva no plano uma seção "Impacto em Dados" com a tabela e a coluna, o que muda, as tabelas e os dashboards que dependem dela e o responsável em Dados a avisar antes do merge. Se a tabela não for copiada, diga isso em uma linha.
