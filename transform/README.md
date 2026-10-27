# transform/ — silver e gold em dbt

Projeto dbt (`dbt-duckdb`) que lê a bronze carregada pela ingestão Python e escreve no mesmo
`data/warehouse.duckdb`.

```bash
# da raiz do repositório (desconecte o DBeaver antes: o DuckDB aceita um só processo escrevendo)
uv run dbt build --project-dir transform --profiles-dir transform
```

`dbt build` roda modelos e testes juntos. Se um teste falhar, os modelos que dependem dele não
são reconstruídos.

## Camadas

```
bronze (Python)        silver (dbt, views/tabelas)            gold (dbt, tabelas)
──────────────         ───────────────────────────            ───────────────────
fit_messages     ──►   stg_fit__activities                    fct_activity
ingestion_manifest     stg_fit__sessions · stg_fit__laps      fct_lap
                       stg_fit__records · stg_fit__timer_events   fct_activity_hr_zone
                       stg_fit__session_hr_zones              fct_weekly_load
                       int_timer_segments · int_records_timed dim_hr_zones (SCD2)
                       int_hr_zone_versions                   dim_date
```

## Grão de cada tabela da gold

| Tabela | Uma linha por | Observação |
|---|---|---|
| `fct_activity` | atividade | Totais oficiais do relógio + `records_*` recalculados dos pontos, para conciliação |
| `fct_lap` | volta de uma atividade | Inclui dinâmica de corrida (passo, oscilação vertical, contato com o solo) |
| `fct_activity_hr_zone` | atividade × zona de FC (0–6) | Tempo calculado pelos pontos × tempo calculado pelo relógio |
| `fct_weekly_load` | semana (segunda a domingo, hora local) | Semanas sem atividade aparecem com zero |
| `dim_hr_zones` | zona × versão da configuração de zonas | SCD tipo 2 |
| `dim_date` | dia, do primeiro dia com atividade até hoje | |

## Decisões e descobertas

- **A chave da atividade vem do arquivo, não do nome.** `activity_id` = número de série do relógio
  + momento de criação do FIT. A mesma atividade pode chegar em dois exports com bytes diferentes.
- **Cadência em passos/min = 2 × (cadence + fractional_cadence).** O FIT grava passadas (um pé).
  Confirmado nos dados: com ×2, o comprimento do passo calculado bate com `avg_step_length` do relógio.
- **Médias ponderadas pelo tempo, sem pausas.** Cada ponto vale até o próximo, limitado ao trecho
  em movimento (`int_timer_segments`). A gravação inteligente tem intervalos de 1 a 24 s, então a
  média simples dos pontos sairia errada.
- **Hora local pelo fuso gravado em cada atividade**, não pelo fuso do computador. O `profiles.yml`
  fixa a sessão em UTC e a conversão usa `timezone('UTC', ...)` (macro `to_local`).
- **SCD2 das zonas derivado dos eventos.** Cada atividade traz a configuração de zonas vigente
  naquele dia; o histórico sai dos dados com window functions. Um `dbt snapshot` só registraria
  mudanças a partir de quando começasse a rodar.
- **No Garmin, o limite da zona pertence à zona de cima** (179 bpm com limite 179 já é Z5).
  Descoberto pela conciliação: com a convenção oposta a diferença era de 223 s em duas corridas;
  com esta, 8,7 s (máximo 2,5 s por zona).

## Testes

- **Genéricos:** `unique`, `not_null`, `relationships`, `accepted_values`, e dois testes próprios em
  `tests/generic/`: `value_between` (faixas plausíveis: FC 30–230, pace 2–30 min/km, lat/long)
  e `unique_combination` (chave composta).
- **Conciliação** (`tests/reconciliation/`): distância e tempo em movimento recalculados × relógio
  (até 1% ou 5 s) e tempo em cada zona × relógio (até 5 s ou 2%).
- **Ponta a ponta em pytest** (`tests/transform/test_dbt_build.py`): corridas FIT sintéticas →
  ingestão → `dbt build` num warehouse temporário. Inclui um caso que **tem que falhar** (total do
  relógio inconsistente com os pontos), provando que a conciliação protege de verdade.
