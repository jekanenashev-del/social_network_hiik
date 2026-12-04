-- Регистронезависимый email (core.users.email)
CREATE EXTENSION IF NOT EXISTS citext;

-- Нечёткий поиск: similarity, % (content.posts.content, core.users.username)
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Мониторинг запросов (администрирование)
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;

-- gen_random_uuid() — альтернативные id, если понадобятся
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Составные GIN-индексы (опционально)
CREATE EXTENSION IF NOT EXISTS btree_gin;
