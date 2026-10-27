-- Exploração da bronze (data/warehouse.duckdb). Abra a conexão em modo SOMENTE LEITURA:
-- o DuckDB aceita um só processo escrevendo por vez, e a ingestão precisa ser esse processo.

-- 1. Acompanhar as cargas: uma linha por execução da ingestão
select run_id, started_at, finished_at, files_seen, files_loaded, files_skipped,
       files_ignored, files_failed, rows_loaded
from bronze.ingestion_runs
order by run_id desc;

-- 2. O que entrou, o que foi ignorado e o que falhou (e por quê)
select source_path, file_kind, status, rows_loaded, error, run_id, processed_at
from bronze.ingestion_manifest
order by processed_at desc;

-- 3. Tipos de mensagem por arquivo
select file_sha256, message_type, count(*) as mensagens
from bronze.fit_messages
group by all
order by file_sha256, mensagens desc;

-- 4. Quais campos cada tipo de mensagem traz (chaves numéricas = mensagens/campos não documentados da Garmin)
select message_type, campo, count(*) as mensagens_com_o_campo
from (select message_type, unnest(json_keys(payload)) as campo from bronze.fit_messages)
group by all
order by message_type, mensagens_com_o_campo desc;

-- 5. Resumo de cada atividade (mensagem "session")
select payload->>'sport'                                          as esporte,
       payload->>'sport_profile_name'                             as perfil,
       (payload->>'start_time')::timestamptz                      as inicio_utc,
       round((payload->>'total_distance')::double / 1000, 2)      as km,
       round((payload->>'total_timer_time')::double / 60, 1)      as minutos,
       payload->>'avg_cadence'                                    as cadencia_media,
       payload->>'total_training_effect'                          as training_effect
from bronze.fit_messages
where message_type = 'session';

-- 6. Pontos da atividade, sem GPS (velocidade em m/s e distância em m, ainda crus)
select (payload->>'timestamp')::timestamptz as ts,
       (payload->>'distance')::double        as distancia_m,
       (payload->>'enhanced_speed')::double  as velocidade_ms,
       (payload->>'cadence')::int            as cadencia,
       (payload->>'enhanced_altitude')::double as altitude_m,
       (payload->>'heart_rate')::int         as fc
from bronze.fit_messages
where message_type = 'record'
order by ts
limit 100;
