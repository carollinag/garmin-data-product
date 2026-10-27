# Fonte de dados: Garmin Connect

A Garmin não tem API aberta para pessoa física (o Connect Developer Program é só para empresas), e
as bibliotecas não oficiais quebram sempre que a Garmin muda o login. Por isso a fonte deste
projeto são **os arquivos que você mesma exporta**, jogados numa pasta: a *landing*.

## Onde salvar

```
personal_project/
└── data/                      ← fora do Git (está no .gitignore), nunca é versionado
    ├── landing/               ← SALVE AQUI os arquivos baixados, do jeito que vieram
    │   ├── <export completo>.zip
    │   └── <atividade avulsa>.zip
    └── warehouse.duckdb       ← criado pela ingestão (bronze, e depois silver/gold)
```

- **Não descompacte nem renomeie nada.** A ingestão abre os zips sozinha, inclusive zip dentro de
  zip, e identifica cada arquivo pelo hash do conteúdo, não pelo nome.
- **Pode jogar o mesmo arquivo duas vezes.** Conteúdo já carregado é pulado.
- Para usar outra pasta, defina `LANDING_DIR` e `WAREHOUSE_PATH` no `.env`.

## Como baixar

### Opção 1 — Uma atividade (na hora)

1. Abra a atividade no **Garmin Connect** pelo navegador (connect.garmin.com).
2. No menu da atividade (ícone de engrenagem ou "⋯"), escolha **Exportar Original**.
3. Vem um `.zip` com o `.fit` dentro. Salve em `data/landing/` sem descompactar.

### Opção 2 — Export completo (histórico inteiro, inclusive sono, HRV, estresse e passos)

1. Entre na sua **Conta Garmin** → **Gerenciamento de dados** → **Exportar seus dados**.
2. Clique em **Solicitar exportação de dados**.
3. A Garmin manda um e-mail com o link de download. Pode demorar.
4. Salve o `.zip` em `data/landing/`, sem descompactar.

> Os nomes dos menus podem mudar. Se não achar, procure "exportar seus dados" na ajuda da Garmin.

## Rodar a ingestão

```bash
uv run python -m src.ingestion.cli
```

Depois, para montar a silver e a gold:

```bash
uv run dbt build --project-dir transform --profiles-dir transform
```

E para ver no dashboard (http://localhost:8501):

```bash
uv run streamlit run src/dashboard/app.py
```

O dashboard só lê e não segura o arquivo, então pode ficar aberto enquanto a ingestão ou a DAG
rodam (ele avisa se pegar o warehouse no meio de uma escrita). Depois de carregar dados novos,
clique em **Atualizar dados**.

Para conferir o resultado da ingestão:

```sql
-- o que entrou, o que foi ignorado e o que falhou (e por quê)
select source_path, file_kind, status, rows_loaded, error from bronze.ingestion_manifest;

-- histórico das execuções
select * from bronze.ingestion_runs order by run_id;
```

## Ver os dados no DBeaver

Consultas prontas em [`sql/explore_bronze.sql`](../sql/explore_bronze.sql) (cargas, manifesto, campos
por tipo de mensagem, resumo das atividades, pontos sem GPS).

1. **Database → New Database Connection → DuckDB**. Em **Path**, aponte para
   `data/warehouse.duckdb`. Aceite o download do driver.
2. Somente leitura: na aba **Driver properties**, defina `duckdb.read_only` = `true`.
   **Não** marque a caixa "Read-only connection" do DBeaver.
3. **Test Connection → Finish**. Para confirmar, `create table teste (x int);` tem que falhar com
   erro de read-only.

O DuckDB aceita **um processo escrevendo ou vários lendo, nunca os dois ao mesmo tempo**. Por isso:
desconecte no DBeaver → rode a ingestão → reconecte.

| Erro | Causa | Solução |
|---|---|---|
| `Can't change read-only status on connection level` | A caixa "Read-only connection" tenta mudar o modo depois de a conexão estar aberta, e o driver do DuckDB não permite | Desmarque a caixa e use a propriedade `duckdb.read_only = true` |
| `Can't open a connection to same database file with a different configuration than existing connections` | Ainda há uma conexão aberta dentro do DBeaver com a configuração anterior | Feche o DBeaver com **Cmd+Q** e abra de novo |
| `Could not set lock on file` (na ingestão ou no DBeaver) | O outro programa está com o arquivo aberto | Desconecte no DBeaver (botão direito → Disconnect) ou espere a ingestão terminar |
| `incompatible storage version` | Driver do DBeaver mais antigo que o DuckDB do projeto | **Driver Manager → DuckDB → Edit → Libraries → Download/Update** para a versão mais recente |

## Privacidade

Arquivos FIT têm **GPS ponto a ponto**, ou seja, mostram onde você mora e por onde corre. Os JSONs
de saúde também são dado pessoal. Por isso `data/` nunca vai para o Git. Os testes e a futura demo
pública usam **arquivos FIT sintéticos**, gerados pelo `Encoder` do SDK oficial
(`tests/ingestion/factories.py`).
