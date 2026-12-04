CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS social;
CREATE SCHEMA IF NOT EXISTS content;
CREATE SCHEMA IF NOT EXISTS messaging;
CREATE SCHEMA IF NOT EXISTS community;
CREATE SCHEMA IF NOT EXISTS moderation;
CREATE SCHEMA IF NOT EXISTS games;

GRANT USAGE ON SCHEMA core, social, content, messaging, community, moderation, games
    TO app_rw;
GRANT USAGE ON SCHEMA core, social, content, messaging, community, moderation, games
    TO app_ro;
