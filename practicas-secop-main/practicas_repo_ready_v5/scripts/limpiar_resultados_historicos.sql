BEGIN;

DELETE FROM matches_oportunidades;
DELETE FROM pipeline_jobs;
DELETE FROM liberacion_procesos_log;

COMMIT;
