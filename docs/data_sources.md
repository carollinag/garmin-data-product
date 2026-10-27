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

Para conferir o resultado:

```sql
-- o que entrou, o que foi ignorado e o que falhou (e por quê)
select source_path, file_kind, status, rows_loaded, error from bronze.ingestion_manifest;

-- histórico das execuções
select * from bronze.ingestion_runs order by run_id;
```

## Privacidade

Arquivos FIT têm **GPS ponto a ponto**, ou seja, mostram onde você mora e por onde corre. Os JSONs
de saúde também são dado pessoal. Por isso `data/` nunca vai para o Git. Os testes e a futura demo
pública usam **arquivos FIT sintéticos**, gerados pelo `Encoder` do SDK oficial
(`tests/ingestion/factories.py`).
