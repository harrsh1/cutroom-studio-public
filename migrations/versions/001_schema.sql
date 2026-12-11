CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE users (
	username VARCHAR(128) NOT NULL, 
	password_hash TEXT NOT NULL, 
	role VARCHAR(32) NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (username)
)

;

CREATE TABLE instagram_accounts (
	owner_id UUID NOT NULL, 
	remote_id VARCHAR(80) NOT NULL, 
	username VARCHAR(128) NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	paused BOOLEAN NOT NULL, 
	auto_allowed BOOLEAN NOT NULL, 
	niche VARCHAR(256) NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner_id) REFERENCES users (id), 
	UNIQUE (remote_id)
)

;
CREATE INDEX ix_instagram_accounts_owner_id ON instagram_accounts (owner_id);

CREATE TABLE oauth_tokens (
	account_id UUID NOT NULL, 
	encrypted TEXT NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	permissions JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;

CREATE TABLE publishing_jobs (
	account_id UUID NOT NULL, 
	slot TIMESTAMP WITH TIME ZONE NOT NULL, 
	state VARCHAR(32) NOT NULL, 
	checkpoint JSONB NOT NULL, 
	attempts INTEGER NOT NULL, 
	revision INTEGER NOT NULL, 
	next_run TIMESTAMP WITH TIME ZONE NOT NULL, 
	error TEXT, 
	container_id VARCHAR(80), 
	publish_intent BOOLEAN NOT NULL, 
	media_id VARCHAR(80), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, slot), 
	UNIQUE (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id), 
	UNIQUE (container_id), 
	UNIQUE (media_id)
)

;
CREATE INDEX ix_publishing_jobs_slot ON publishing_jobs (slot);
CREATE INDEX ix_publishing_jobs_state ON publishing_jobs (state);
CREATE INDEX ix_publishing_jobs_next_run ON publishing_jobs (next_run);
CREATE INDEX ix_publishing_jobs_account_id ON publishing_jobs (account_id);

CREATE TABLE brand_profiles (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_brand_profiles_account_id ON brand_profiles (account_id);
CREATE INDEX ix_brand_profiles_job_id ON brand_profiles (job_id);

CREATE TABLE style_profiles (
	version INTEGER NOT NULL, 
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_style_profiles_job_id ON style_profiles (job_id);
CREATE INDEX ix_style_profiles_account_id ON style_profiles (account_id);

CREATE TABLE reference_videos (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_reference_videos_account_id ON reference_videos (account_id);
CREATE INDEX ix_reference_videos_job_id ON reference_videos (job_id);

CREATE TABLE trend_reports (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_trend_reports_account_id ON trend_reports (account_id);
CREATE INDEX ix_trend_reports_job_id ON trend_reports (job_id);

CREATE TABLE content_ideas (
	embedding VECTOR(1536), 
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_content_ideas_account_id ON content_ideas (account_id);
CREATE INDEX ix_content_ideas_job_id ON content_ideas (job_id);

CREATE TABLE creative_briefs (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_creative_briefs_job_id ON creative_briefs (job_id);
CREATE INDEX ix_creative_briefs_account_id ON creative_briefs (account_id);

CREATE TABLE scripts (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_scripts_account_id ON scripts (account_id);
CREATE INDEX ix_scripts_job_id ON scripts (job_id);

CREATE TABLE assets (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_assets_account_id ON assets (account_id);
CREATE INDEX ix_assets_job_id ON assets (job_id);

CREATE TABLE editing_manifests (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_editing_manifests_account_id ON editing_manifests (account_id);
CREATE INDEX ix_editing_manifests_job_id ON editing_manifests (job_id);

CREATE TABLE rendered_videos (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_rendered_videos_job_id ON rendered_videos (job_id);
CREATE INDEX ix_rendered_videos_account_id ON rendered_videos (account_id);

CREATE TABLE qa_runs (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_qa_runs_account_id ON qa_runs (account_id);
CREATE INDEX ix_qa_runs_job_id ON qa_runs (job_id);

CREATE TABLE captions (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_captions_account_id ON captions (account_id);
CREATE INDEX ix_captions_job_id ON captions (job_id);

CREATE TABLE hashtags (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_hashtags_account_id ON hashtags (account_id);
CREATE INDEX ix_hashtags_job_id ON hashtags (job_id);

CREATE TABLE approval_requests (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_approval_requests_account_id ON approval_requests (account_id);
CREATE INDEX ix_approval_requests_job_id ON approval_requests (job_id);

CREATE TABLE published_reels (
	remote_id VARCHAR(80) NOT NULL, 
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	UNIQUE (remote_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_published_reels_job_id ON published_reels (job_id);
CREATE INDEX ix_published_reels_account_id ON published_reels (account_id);

CREATE TABLE instagram_insights (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_instagram_insights_account_id ON instagram_insights (account_id);
CREATE INDEX ix_instagram_insights_job_id ON instagram_insights (job_id);

CREATE TABLE experiments (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_experiments_job_id ON experiments (job_id);
CREATE INDEX ix_experiments_account_id ON experiments (account_id);

CREATE TABLE learning_recommendations (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_learning_recommendations_account_id ON learning_recommendations (account_id);
CREATE INDEX ix_learning_recommendations_job_id ON learning_recommendations (job_id);

CREATE TABLE agent_runs (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_agent_runs_account_id ON agent_runs (account_id);
CREATE INDEX ix_agent_runs_job_id ON agent_runs (job_id);

CREATE TABLE agent_messages (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_agent_messages_account_id ON agent_messages (account_id);
CREATE INDEX ix_agent_messages_job_id ON agent_messages (job_id);

CREATE TABLE tool_executions (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_tool_executions_job_id ON tool_executions (job_id);
CREATE INDEX ix_tool_executions_account_id ON tool_executions (account_id);

CREATE TABLE scheduled_tasks (
	due TIMESTAMP WITH TIME ZONE NOT NULL, 
	done BOOLEAN, 
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_scheduled_tasks_job_id ON scheduled_tasks (job_id);
CREATE INDEX ix_scheduled_tasks_account_id ON scheduled_tasks (account_id);
CREATE INDEX ix_scheduled_tasks_due ON scheduled_tasks (due);

CREATE TABLE system_settings (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_system_settings_job_id ON system_settings (job_id);
CREATE INDEX ix_system_settings_account_id ON system_settings (account_id);

CREATE TABLE audit_logs (
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_audit_logs_job_id ON audit_logs (job_id);
CREATE INDEX ix_audit_logs_account_id ON audit_logs (account_id);

CREATE TABLE reference_analysis (
	reference_id UUID, 
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	UNIQUE (reference_id), 
	FOREIGN KEY(reference_id) REFERENCES reference_videos (id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_reference_analysis_account_id ON reference_analysis (account_id);
CREATE INDEX ix_reference_analysis_job_id ON reference_analysis (job_id);

CREATE TABLE asset_licenses (
	asset_id UUID NOT NULL, 
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(asset_id) REFERENCES assets (id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_asset_licenses_job_id ON asset_licenses (job_id);
CREATE INDEX ix_asset_licenses_account_id ON asset_licenses (account_id);

CREATE TABLE qa_checks (
	qa_id UUID NOT NULL, 
	account_id UUID NOT NULL, 
	job_id UUID, 
	key VARCHAR(200) NOT NULL, 
	payload JSONB NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (account_id, key), 
	FOREIGN KEY(job_id, account_id) REFERENCES publishing_jobs (id, account_id), 
	FOREIGN KEY(qa_id) REFERENCES qa_runs (id), 
	FOREIGN KEY(account_id) REFERENCES instagram_accounts (id)
)

;
CREATE INDEX ix_qa_checks_account_id ON qa_checks (account_id);
CREATE INDEX ix_qa_checks_job_id ON qa_checks (job_id);
