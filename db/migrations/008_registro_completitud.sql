-- 008_registro_completitud.sql — Génesis: columnas que el repositorio ya envía.
-- Proyecto: ageylurlyqdyfwnhpkhv (sa-east-1). Idempotente.
-- completion_submission_id: idempotencia de finalización (spec 002 REQ-GN-2xx).
-- tesla completed_at: marca de día completado.

ALTER TABLE public.user_experiences
  ADD COLUMN IF NOT EXISTS completion_submission_id UUID;

ALTER TABLE public.tesla_369_logs
  ADD COLUMN IF NOT EXISTS completed_at TIMESTAMP WITH TIME ZONE;
