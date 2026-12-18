export type Role = "administrator" | "ml_engineer" | "business_analyst" | "viewer";

export type SessionUser = {
  username: string;
  role: Role | string;
};

export type Page<T> = {
  items: T[];
  total: number;
  limit: number;
  offset: number;
};

export type DatasetRow = {
  dataset_version: string;
  outcome: string;
  source: string;
  profile: string;
  training_allowed: boolean;
  license_note: string;
};

export type ExperimentItem = {
  name: string;
  experiment_id: string;
};

export type ExperimentRun = {
  run_id: string;
  status: string;
};

export type ModelVersion = {
  version: string;
  aliases: string[];
  run_id: string;
};

export type ModelList = {
  model_name: string;
  champion_version: string | null;
  items: ModelVersion[];
};

export type ForecastPoint = {
  item_id: string;
  store_id: string;
  origin_date: string;
  target_date: string;
  horizon: number;
  prediction: number;
  model_version: string;
  dataset_version: string;
  feature_pipeline_version: string;
};

export type ForecastJob = {
  progress?: { done: number; total: number; attempts: number } | null;
  can_cancel?: boolean;
  has_more?: boolean;
  id: string;
  status: string;
  dataset_version: string;
  origin: string;
  model_name: string;
  model_version: string;
  error: string | null;
  rows: ForecastPoint[];
};

export type InventoryDecision = {
  item_id: string;
  store_id: string;
  source: string;
  status: string;
  order_quantity: number | null;
  reason: string;
};

export type PipelineRun = {
  id?: string;
  flow_name?: string;
  status?: string;
  prefect_flow_run_id?: string | null;
  failure_reason?: string | null;
  stage?: string | null;
  created_at?: string;
  updated_at?: string;
  idempotency_key?: string;
  artifact_ref?: string | null;
};

export type PipelineRequest = {
  id: string;
  flow_name: string;
  idempotency_key: string;
  request_status: string;
  requested_by: string;
  created_at: string;
  pipeline_run_id: string | null;
  run_status: string | null;
  prefect_flow_run_id: string | null;
  failure_reason: string | null;
};

export type Deployment = {
  id: string;
  model_name: string;
  version: string;
  previous_champion: string | null;
  status: string;
  health_detail: string | null;
  requested_by: string;
  decided_by: string | null;
  note: string | null;
  rollback_of: string | null;
  created_at: string;
};

export type MonitoringSummary = {
  status: string;
  performance: string;
  detail?: string;
  scenario?: string | null;
  synthetic?: boolean | null;
  data_drift_detected?: boolean | null;
  prediction_drift_detected?: boolean | null;
  concept_drift_claimed?: boolean;
};

export type PerformanceReport = {
  status: string;
  detail?: string;
  metrics?: Record<string, number | null>;
  wape_by_store?: Record<string, number | null>;
  wape_by_category?: Record<string, number | null>;
  wape_by_horizon?: Record<string, number | null>;
  window?: { first_target: string; last_target: string };
  clock?: string;
  scored_rows?: number;
  pending_rows?: number;
  wape_threshold?: number;
  performance_degraded?: boolean;
  model_version?: string;
  job_id?: string;
};

export type AuditEvent = {
  id: string;
  actor: string;
  action: string;
  target: string;
  request_id: string;
  outcome: string;
  created_at: string;
};

export type UserRecord = {
  id: string;
  username: string;
  role: string;
};
