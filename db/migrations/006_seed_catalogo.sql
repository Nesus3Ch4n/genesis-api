-- 006_seed_catalogo.sql — Génesis: catálogo inicial mínimo (seed versionado).
-- Proyecto: ageylurlyqdyfwnhpkhv (sa-east-1). Idempotente (ON CONFLICT DO NOTHING).
-- Textos neutros, sin promesas terapéuticas; imágenes TBD (rutas placeholder).

INSERT INTO public.experiences (id, title, description, target_archetype, target_capability, xp_reward) VALUES
  ('31693836-3d39-4a38-b783-202fd4ec06a8', 'Un paso a la vez', 'Avanza con intención y deja un pequeño espacio para ajustar el camino.', 'EJECUTOR_RIGIDO', 'flexibilidad', 50),
  ('4c653822-3006-4f84-bdd1-6c5bd367d3b9', 'Mapa del día', 'Dibuja el rumbo de hoy en tres líneas antes de empezar.', 'CONSTRUCTOR_SIN_ESTRUCTURA', 'direccion', 50),
  ('29c16dd8-2de3-49d1-9d7c-52a5bd55d5c4', 'Pausa de tres respiraciones', 'Detente un momento y registra cómo llegas antes de seguir.', 'ANALISTA_PARALIZADO', 'presencia', 50),
  ('119518f6-c925-4d2b-8132-3add27c2830e', 'Pequeño placer presente', 'Elige un momento del día para disfrutarlo sin prisa.', 'SONADOR_DESCONECTADO', 'disfrute', 50),
  ('cbaa3e54-2073-4d78-b2d3-d19a310dfe6b', 'Ritmo sostenido', 'Alterna hacer y pausar manteniendo tu balance de hoy.', 'BUSCADOR_EQUILIBRADO', 'descanso', 50)
ON CONFLICT (id) DO NOTHING;

INSERT INTO public.avatar_items (id, name, category, price_xp, image_url) VALUES
  ('32cc9493-5122-4296-bcf5-adeca1ee2b40', 'Bufanda de lino', 'Prenda', 40, '/avatars/bufanda.svg'),
  ('c2628207-6873-4a73-9cc7-f23052052ea5', 'Broche de hojas', 'Accesorio', 80, '/avatars/broche.svg'),
  ('d33a31b9-6fad-4ab4-a47d-34e6f2491472', 'Amanecer', 'Fondo', 150, '/avatars/amanecer.svg'),
  ('b58183d8-748c-41ad-9b30-5a021c3d15b6', 'Gafas redondas', 'Accesorio', 100, '/avatars/gafas.svg'),
  ('c26c4e6e-90de-43cf-a482-725b8fd3bb62', 'Suéter oliva', 'Prenda', 120, '/avatars/sueter.svg'),
  ('a696d7cb-994b-4d02-affe-68a764f94bcb', 'Jardín', 'Fondo', 200, '/avatars/jardin.svg')
ON CONFLICT (id) DO NOTHING;
