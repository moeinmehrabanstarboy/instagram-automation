-- Cover foreign-key columns used by joins and parent-row deletes/updates.
-- These indexes are additive and do not change application data or access policy.

CREATE INDEX IF NOT EXISTS research_topics_source_id_idx
    ON research_topics(source_id);

CREATE INDEX IF NOT EXISTS case_evidence_case_id_idx
    ON case_evidence(case_id);
CREATE INDEX IF NOT EXISTS case_evidence_source_id_idx
    ON case_evidence(source_id);

CREATE INDEX IF NOT EXISTS content_items_topic_id_idx
    ON content_items(topic_id);

CREATE INDEX IF NOT EXISTS publishing_logs_content_id_idx
    ON publishing_logs(content_id);
CREATE INDEX IF NOT EXISTS publishing_logs_queue_id_idx
    ON publishing_logs(queue_id);

CREATE INDEX IF NOT EXISTS automation_errors_run_id_idx
    ON automation_errors(run_id);

CREATE INDEX IF NOT EXISTS usage_events_run_id_idx
    ON usage_events(run_id);
