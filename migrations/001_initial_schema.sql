-- PostgreSQL schema for ردپای حقیقت. Apply with scripts/migrate.py.
-- gen_random_uuid() is built into supported PostgreSQL versions; no extension install is needed.

CREATE TABLE IF NOT EXISTS sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    url TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    publisher TEXT NOT NULL DEFAULT '',
    excerpt TEXT NOT NULL DEFAULT '',
    published_at TIMESTAMPTZ,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT sources_url_https CHECK (url LIKE 'https://%')
);

CREATE TABLE IF NOT EXISTS research_topics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID UNIQUE,
    topic TEXT NOT NULL,
    source_id UUID REFERENCES sources(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','processing','completed','rejected')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS cases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_ref TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'unverified' CHECK (status IN ('unverified','researching','verified','restricted','closed')),
    public_identity_allowed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS case_evidence (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    source_id UUID REFERENCES sources(id) ON DELETE SET NULL,
    evidence_type TEXT NOT NULL DEFAULT 'public_source',
    summary TEXT NOT NULL,
    verification_status TEXT NOT NULL DEFAULT 'unverified' CHECK (verification_status IN ('unverified','corroborated','disputed','rejected')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS content_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID UNIQUE,
    topic_id UUID REFERENCES research_topics(id) ON DELETE SET NULL,
    content_type TEXT NOT NULL DEFAULT 'educational' CHECK (content_type IN ('educational','anonymized_report','case_report')),
    title_fa TEXT NOT NULL,
    caption_fa TEXT NOT NULL,
    caption_en TEXT NOT NULL,
    reel_script_fa TEXT NOT NULL DEFAULT '',
    slides JSONB NOT NULL DEFAULT '[]'::jsonb,
    hashtags_fa JSONB NOT NULL DEFAULT '[]'::jsonb,
    hashtags_en JSONB NOT NULL DEFAULT '[]'::jsonb,
    sources JSONB NOT NULL DEFAULT '[]'::jsonb,
    generation_mode TEXT NOT NULL DEFAULT 'gemini' CHECK (generation_mode IN ('gemini','fallback')),
    generation_warning TEXT NOT NULL DEFAULT '',
    safety_status TEXT NOT NULL DEFAULT 'pending' CHECK (safety_status IN ('pending','passed','blocked','manual_review')),
    safety_reasons JSONB NOT NULL DEFAULT '[]'::jsonb,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','queued','published','failed','blocked')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE content_items ADD COLUMN IF NOT EXISTS generation_mode TEXT NOT NULL DEFAULT 'gemini'
    CHECK (generation_mode IN ('gemini','fallback'));
ALTER TABLE content_items ADD COLUMN IF NOT EXISTS generation_warning TEXT NOT NULL DEFAULT '';

-- Keep uncertain Instagram outcomes explicit on the content record as well as the queue.
ALTER TABLE content_items DROP CONSTRAINT IF EXISTS content_items_status_check;
ALTER TABLE content_items ADD CONSTRAINT content_items_status_check
    CHECK (status IN ('draft','queued','published','failed','blocked','manual_review'));

CREATE TABLE IF NOT EXISTS content_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    content_id UUID NOT NULL REFERENCES content_items(id) ON DELETE CASCADE,
    version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(content_id, version)
);

CREATE TABLE IF NOT EXISTS media_assets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    content_id UUID NOT NULL REFERENCES content_items(id) ON DELETE CASCADE,
    media_type TEXT NOT NULL CHECK (media_type IN ('image','video')),
    storage_path TEXT NOT NULL,
    public_url TEXT,
    checksum_sha256 TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(content_id, storage_path)
);

CREATE TABLE IF NOT EXISTS publishing_accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    platform TEXT NOT NULL DEFAULT 'instagram',
    external_account_id TEXT NOT NULL UNIQUE,
    display_label TEXT NOT NULL DEFAULT '',
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS publishing_queue (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    content_id UUID NOT NULL REFERENCES content_items(id) ON DELETE CASCADE,
    scheduled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','preparing','processing','published','failed','cancelled','manual_review')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    max_attempts INTEGER NOT NULL DEFAULT 4 CHECK (max_attempts BETWEEN 1 AND 10),
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(content_id)
);

CREATE INDEX IF NOT EXISTS publishing_queue_ready_idx ON publishing_queue(status, scheduled_at);

CREATE TABLE IF NOT EXISTS publishing_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    queue_id UUID REFERENCES publishing_queue(id) ON DELETE SET NULL,
    content_id UUID REFERENCES content_items(id) ON DELETE SET NULL,
    platform TEXT NOT NULL DEFAULT 'instagram',
    external_media_id TEXT,
    status TEXT NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS analytics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    content_id UUID REFERENCES content_items(id) ON DELETE CASCADE,
    external_media_id TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    metric_value NUMERIC NOT NULL,
    captured_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS analytics_media_captured_idx
    ON analytics(external_media_id, captured_at DESC);
CREATE INDEX IF NOT EXISTS analytics_content_captured_idx
    ON analytics(content_id, captured_at DESC);

-- Deduplicate legacy snapshots before adding the idempotency index.
DELETE FROM analytics older
USING analytics newer
WHERE older.external_media_id = newer.external_media_id
  AND older.metric_name = newer.metric_name
  AND older.captured_at = newer.captured_at
  AND older.id < newer.id;

-- A metric is sampled at most once per hour for a given Instagram media item.
-- Repeated workflow runs update the same snapshot instead of duplicating rows.
CREATE UNIQUE INDEX IF NOT EXISTS analytics_snapshot_unique_idx
    ON analytics(external_media_id, metric_name, captured_at);

CREATE TABLE IF NOT EXISTS automation_runs (
    id UUID PRIMARY KEY,
    run_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running','completed','failed','paused')),
    current_stage TEXT NOT NULL DEFAULT 'initializing',
    resume_count INTEGER NOT NULL DEFAULT 0 CHECK (resume_count >= 0),
    max_resume_count INTEGER NOT NULL DEFAULT 5 CHECK (max_resume_count > 0),
    error_summary TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS job_checkpoints (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID NOT NULL REFERENCES automation_runs(id) ON DELETE CASCADE,
    stage TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('started','completed','failed')),
    result JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(run_id, stage)
);

CREATE TABLE IF NOT EXISTS automation_errors (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID REFERENCES automation_runs(id) ON DELETE SET NULL,
    stage TEXT NOT NULL,
    error_type TEXT NOT NULL,
    safe_message TEXT NOT NULL,
    retryable BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS usage_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID REFERENCES automation_runs(id) ON DELETE SET NULL,
    service TEXT NOT NULL CHECK (service ~ '^[a-z][a-z0-9_]{0,40}$'),
    metric TEXT NOT NULL CHECK (metric ~ '^[a-z][a-z0-9_]{0,60}$'),
    quantity NUMERIC NOT NULL CHECK (quantity >= 0),
    unit TEXT NOT NULL CHECK (unit ~ '^[a-z][a-z0-9_]{0,20}$'),
    event_key TEXT NOT NULL UNIQUE,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS usage_events_occurred_idx
    ON usage_events(occurred_at DESC, service, metric);

CREATE TABLE IF NOT EXISTS audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    actor TEXT NOT NULL DEFAULT 'system',
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS system_settings (
    key TEXT PRIMARY KEY,
    value JSONB NOT NULL,
    is_secret BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Dashboard access is not exposed to anon/authenticated by this initial schema.
-- Backend CI uses a server-side database connection; never put this credential in browser code.
ALTER TABLE sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE research_topics ENABLE ROW LEVEL SECURITY;
ALTER TABLE cases ENABLE ROW LEVEL SECURITY;
ALTER TABLE case_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE content_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE content_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE media_assets ENABLE ROW LEVEL SECURITY;
ALTER TABLE publishing_accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE publishing_queue ENABLE ROW LEVEL SECURITY;
ALTER TABLE publishing_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics ENABLE ROW LEVEL SECURITY;
ALTER TABLE usage_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE automation_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_checkpoints ENABLE ROW LEVEL SECURITY;
ALTER TABLE automation_errors ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE system_settings ENABLE ROW LEVEL SECURITY;
