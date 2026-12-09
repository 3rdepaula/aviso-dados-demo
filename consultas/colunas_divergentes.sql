-- Onde a mesma informação já tem tipos diferentes hoje (estado antigo, que nenhuma PR mostra).
-- Rodar no Databricks, só leitura. Troque o catálogo pelo de produção.
-- Consulta ainda não executada: confira o resultado antes de usar o número.
SELECT
  CASE WHEN lower(column_name) LIKE '%cnpj%' THEN 'cnpj' ELSE 'cpf' END AS informacao,
  data_type,
  count(*) AS colunas,
  slice(collect_list(concat_ws('.', table_schema, table_name, column_name)), 1, 5) AS exemplos
FROM system.information_schema.columns
WHERE table_catalog = 'datahub_production'
  AND (lower(column_name) LIKE '%cnpj%' OR lower(column_name) LIKE '%cpf%')
GROUP BY 1, 2
ORDER BY 1, 3 DESC;
