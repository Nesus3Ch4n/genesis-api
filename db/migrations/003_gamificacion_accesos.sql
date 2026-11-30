-- 003_gamificacion_accesos.sql — Génesis: tienda, inventario, códigos Ebook + RLS.
-- Proyecto: ageylurlyqdyfwnhpkhv (sa-east-1). Idempotente. Requiere 001 y 002.
-- access_codes: MVP sin pasarela (decisión R4). Sin políticas públicas: solo backend
-- (rol postgres vía pooler, bypass RLS). Nunca exponer códigos al cliente.

CREATE TABLE IF NOT EXISTS public.avatar_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price_xp INT NOT NULL,
    image_url TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc', NOW())
);

CREATE TABLE IF NOT EXISTS public.user_avatar_inventory (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    item_id UUID NOT NULL REFERENCES public.avatar_items(id) ON DELETE CASCADE,
    is_equipped BOOLEAN NOT NULL DEFAULT FALSE,
    purchased_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc', NOW()),
    UNIQUE(user_id, item_id)
);

CREATE TABLE IF NOT EXISTS public.access_codes (
    code TEXT PRIMARY KEY,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    redeemed_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    redeemed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc', NOW())
);

ALTER TABLE public.avatar_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_avatar_inventory ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.access_codes ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "avatar_items_read_all" ON public.avatar_items;
CREATE POLICY "avatar_items_read_all" ON public.avatar_items
    FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "inventory_own" ON public.user_avatar_inventory;
CREATE POLICY "inventory_own" ON public.user_avatar_inventory
    FOR ALL USING (auth.uid() = user_id);

-- access_codes: SIN políticas públicas a propósito. Solo backend (service-side).
