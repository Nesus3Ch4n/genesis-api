-- 002_experiencias.sql — Génesis: catálogo, asignación con bloqueo, rutina 3-6-9 + RLS.
-- Proyecto: ageylurlyqdyfwnhpkhv (sa-east-1). Idempotente. Requiere 001_core.sql.

CREATE TABLE IF NOT EXISTS public.experiences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    target_archetype arquetipo_enum NOT NULL,
    target_capability TEXT NOT NULL,
    xp_reward INT NOT NULL DEFAULT 50,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc', NOW())
);

CREATE TABLE IF NOT EXISTS public.user_experiences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    experience_id UUID NOT NULL REFERENCES public.experiences(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'LOCKED_INTERFACE',
    selected_emotion TEXT,
    journal_entry TEXT,
    reflection_rating INT CHECK (reflection_rating BETWEEN 1 AND 5),
    completed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc', NOW())
);

CREATE TABLE IF NOT EXISTS public.tesla_369_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    affirmation_statement TEXT NOT NULL,
    morning_entries JSONB DEFAULT '[]'::jsonb,
    afternoon_entries JSONB DEFAULT '[]'::jsonb,
    night_entries JSONB DEFAULT '[]'::jsonb,
    is_completed BOOLEAN DEFAULT FALSE,
    log_date DATE NOT NULL DEFAULT CURRENT_DATE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc', NOW()),
    UNIQUE(user_id, log_date)
);

ALTER TABLE public.experiences ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_experiences ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tesla_369_logs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "experiences_read_all" ON public.experiences;
CREATE POLICY "experiences_read_all" ON public.experiences
    FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "user_experiences_own" ON public.user_experiences;
CREATE POLICY "user_experiences_own" ON public.user_experiences
    FOR ALL USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "tesla369_own" ON public.tesla_369_logs;
CREATE POLICY "tesla369_own" ON public.tesla_369_logs
    FOR ALL USING (auth.uid() = user_id);
