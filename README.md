# Génesis API — Backend (FastAPI + Pydantic v2)

Microservicio de dominio: arquetipos, experiencias, rutina 3-6-9. Despliegue en Vercel
(funciones Python serverless). Gobernanza y specs viven en `genesis-web`
(`docs/`, `directives/`, `.kiro/specs/` — fuente única).

## Layout (Screaming Architecture)

- `backend/app/domain/` reglas puras (sin I/O)
- `backend/app/application/` casos de uso
- `backend/app/infrastructure/` Supabase, repositorios
- `backend/app/api/v1/` routers REST
- `supabase/` config + seed · `db/migrations/` SQL versionado (001–003 aplicadas)

## Supabase

- Proyecto `genesis` (`sa-east-1`). Tablas: profiles, capability_assessments,
  experiences, user_experiences, tesla_369_logs, avatar_items,
  user_avatar_inventory, access_codes. RLS completas (ver `db/migrations/`).

## Comandos

- `pip install -r requirements.txt` · `pytest` · `ruff check .`
- `.env` local desde `.env.example` (nunca commitear valores).
