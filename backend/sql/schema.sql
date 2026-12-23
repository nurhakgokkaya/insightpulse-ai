-- InsightPulse AI — PostgreSQL Schema Reference
-- Matches SQLAlchemy models in backend/app/models.py
-- Note: Uploaded datasets also receive isolated dynamic tables named ds_<12hex>.

CREATE TABLE IF NOT EXISTS datasets (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    table_name VARCHAR(64) NOT NULL UNIQUE,
    row_count INTEGER NOT NULL DEFAULT 0,
    col_count INTEGER NOT NULL DEFAULT 0,
    schema_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    profile_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_datasets_created_at ON datasets(created_at DESC);

CREATE TABLE IF NOT EXISTS analyses (
    id VARCHAR(36) PRIMARY KEY,
    dataset_id VARCHAR(36) NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    question TEXT NOT NULL,
    title VARCHAR(200) NOT NULL,
    sql_query TEXT NOT NULL,
    chart_type VARCHAR(20) NOT NULL DEFAULT 'bar',
    x_key VARCHAR(64) NULL,
    y_key VARCHAR(64) NULL,
    result_columns JSONB NOT NULL DEFAULT '[]'::jsonb,
    result_rows JSONB NOT NULL DEFAULT '[]'::jsonb,
    insight_text TEXT NOT NULL DEFAULT '',
    mode VARCHAR(32) NOT NULL DEFAULT 'smart-sql',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_analyses_dataset_id ON analyses(dataset_id);
CREATE INDEX IF NOT EXISTS idx_analyses_created_at ON analyses(created_at DESC);
