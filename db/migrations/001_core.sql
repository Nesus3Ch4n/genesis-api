-- 001_core.sql — Génesis: enum + perfiles + evaluaciones + RLS (spec 000, R3).
-- Proyecto: ageylurlyqdyfwnhpkhv (sa-east-1). Idempotente.
-- R3: RLS completas (el doc original dejaba huecos: INSERT en profiles/assessments).

CREATE TYPE arquetipo_enum AS ENUM (
    'CONSTRUCTOR_SIN_ESTRUCTURA',
    'ANALISTA_PARALIZADO',
    'EJECUTOR_RIGIDO',
    'SONADOR_DESCONECTADO',
    'BUSCADOR_EQUILIBRADO'
);

CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    birth_date TIMESTAMP WITH TIME ZONE,
    birth_time TIME,
    birth_place TEXT,
    xp_points INT NOT NULL DEFAULT 0,
    streak_days INT NOT NULL DEFAULT 0,
    current_archetype arquetipo_enum,
    access_type TEXT NOT NULL DEFAULT 'SUBSCRIPTION',
    access_expires_at TIMESTAMP WITH TIME ZONE,
    referred_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc', NOW()),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc', NOW())
);

CREATE TABLE IF NOT EXISTS public.capability_assessments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    presence_score INT CHECK (presence_score BETWEEN -50 AND 50),
    self_worth_score INT CHECK (self_worth_score BETWEEN -50 AND 50),
    security_score INT CHECK (security_score BETWEEN -50 AND 50),
    direction_score INT CHECK (direction_score BETWEEN -50 AND 50),
    flexibility_score INT CHECK (flexibility_score BETWEEN -50 AND 50),
    bonds_score INT CHECK (bonds_score BETWEEN -50 AND 50),
    purpose_score INT CHECK (purpose_score BETWEEN -50 AND 50),
    rest_score INT CHECK (rest_score BETWEEN -50 AND 50),
    enjoyment_score INT CHECK (enjoyment_score BETWEEN -50 AND 50),
    assigned_archetype arquetipo_enum NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc', NOW())
);

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.capability_assessments ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "profiles_select_own" ON public.profiles;
CREATE POLICY "profiles_select_own" ON public.profiles
    FOR SELECT USING (auth.uid() = id);

DROP POLICY IF EXISTS "profiles_insert_own" ON public.profiles;
CREATE POLICY "profiles_insert_own" ON public.profiles
    FOR INSERT WITH CHECK (auth.uid() = id);

DROP POLICY IF EXISTS "profiles_update_own" ON public.profiles;
CREATE POLICY "profiles_update_own" ON public.profiles
    FOR UPDATE USING (auth.uid() = id);

DROP POLICY IF EXISTS "assessments_select_own" ON public.capability_assessments;
CREATE POLICY "assessments_select_own" ON public.capability_assessments
    FOR SELECT USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "assessments_insert_own" ON public.capability_assessments;
CREATE POLICY "assessments_insert_own" ON public.capability_assessments
    FOR INSERT WITH CHECK (auth.uid() = user_id);
