-- 005_assessment_versionado.sql — Génesis: columnas que el repositorio ya envía.
-- Proyecto: ageylurlyqdyfwnhpkhv (sa-east-1). Idempotente.
-- instrument_version/engine_version: el API siempre los envía ("TBD" hasta calibrar).
-- submission_id: idempotencia futura por reenvío (T-GN, REQ-GN-137/138); nullable sin constraint por ahora.

ALTER TABLE public.capability_assessments
  ADD COLUMN IF NOT EXISTS instrument_version TEXT NOT NULL DEFAULT 'TBD',
  ADD COLUMN IF NOT EXISTS engine_version TEXT NOT NULL DEFAULT 'TBD',
  ADD COLUMN IF NOT EXISTS submission_id UUID;
