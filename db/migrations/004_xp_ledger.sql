-- 004_xp_ledger.sql — Génesis: libro de XP con idempotencia por (usuario, evento, fuente).
-- Proyecto: ageylurlyqdyfwnhpkhv (sa-east-1). Idempotente. Lo exige el repositorio
-- SupabaseGamificacionRepository (grant_xp idempotente + get_ledger_entry por usuario).

CREATE TABLE IF NOT EXISTS public.xp_ledger (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  event_type TEXT NOT NULL,
  source_id UUID NOT NULL,
  amount INT NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc', NOW()),
  UNIQUE(user_id, event_type, source_id)
);

ALTER TABLE public.xp_ledger ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "ledger_own" ON public.xp_ledger;
CREATE POLICY "ledger_own" ON public.xp_ledger
    FOR ALL USING (auth.uid() = user_id);
