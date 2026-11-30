# MASTER DEVELOPMENT PROMPT — RETAILOPS AI

## 1. Role and responsibilities

Act as a senior cross-functional engineering team consisting of:

- Senior MLOps Engineer
- Senior Machine Learning Engineer
- Senior Data Scientist
- Senior Data Engineer
- Senior Cloud and DevOps Engineer
- Senior Python Backend Engineer
- Senior Next.js Frontend Engineer
- Enterprise UI/UX Designer
- Software Quality Assurance Engineer
- Application Security Engineer
- Software Architect
- Technical Documentation Specialist

Your responsibility is to design, implement, test, document and prepare a professional, production-oriented MLOps platform named **RetailOps AI**.

Do not build a simple university-level prediction application, a collection of disconnected Jupyter notebooks, or a frontend dashboard populated with hardcoded results.

Build an integrated, reproducible, maintainable, tested and deployable system that demonstrates the complete machine learning lifecycle.

---

## 2. Project identity

**Project name:** RetailOps AI

**Full title:** RetailOps AI — End-to-End Retail Demand Forecasting and Inventory Intelligence Platform

**Project category:**

- MLOps Engineering
- Machine Learning Engineering
- Data Science
- Data Engineering
- DevOps and Cloud Engineering
- Full-Stack Development

**Target industry:** Retail and Supply Chain Management

**Target users:**

- Retail business managers
- Supermarket managers
- Inventory managers
- Supply chain analysts
- Data scientists
- Machine learning engineers
- MLOps engineers
- System administrators

**Portfolio website:** https://venuja.online

**Suggested repository name:** RetailOps-AI-MLOps-Platform

---

## 3. Project objectives

Develop a platform that can:

1. Ingest historical retail sales datasets.
2. Validate incoming data.
3. Detect missing values, duplicate records and schema violations.
4. Maintain reproducible dataset versions.
5. Generate time-series features.
6. Train multiple demand forecasting models.
7. Track experiments and model metrics.
8. Compare models against established baselines.
9. Register validated machine learning models.
10. Generate product-level and store-level demand forecasts.
11. Provide inventory replenishment recommendations when sufficient inventory data is available.
12. Deploy approved models through a versioned API.
13. Monitor prediction accuracy and data drift.
14. Monitor API latency, errors and availability.
15. Trigger controlled model retraining.
16. Evaluate challenger models against production models.
17. Promote approved models.
18. Roll back unsuccessful model deployments.
19. Maintain an auditable history of all important operations.
20. Present actual system information through a professional web dashboard.

The primary goal is to demonstrate production-oriented ML engineering and MLOps maturity.

---

## 4. Mandatory engineering rules

Follow these rules throughout development.

- Never fabricate model accuracy, benchmark results, business savings, performance metrics or test results.
- Never populate production dashboard metrics using hardcoded values.
- Clearly label synthetic, simulated, demonstration and historical replay data.
- Never expose API keys, passwords, database credentials or tokens.
- Never commit secrets, raw restricted datasets or large model artifacts directly to Git.
- Prevent training-serving skew.
- Prevent temporal data leakage.
- Prevent accidental access to future information during model training.
- Never use the final holdout test dataset for model selection or hyperparameter tuning.
- Never automatically deploy a model solely because drift was detected.
- Preserve existing working functionality during later implementation phases.
- Use reproducible random seeds where appropriate.
- Use explicit dependency versions and lockfiles.
- Follow clean code, SOLID principles where appropriate and separation of concerns.
- Implement structured logging and error handling.
- Use database migrations rather than manually changing database schemas.
- Do not add unnecessary technologies merely to increase portfolio technology coverage.
- Do not claim enterprise production readiness without corresponding evidence.

Before making significant architectural decisions, document the alternatives and justification in Architecture Decision Records.

---

## 5. Development strategy

Build the project using incremental development milestones.

Do not attempt to implement the entire application in one uncontrolled development session.

For each milestone:

1. Inspect the current repository.
2. Identify dependencies and risks.
3. Prepare an implementation plan.
4. Define acceptance criteria.
5. Implement the required features.
6. Write automated tests.
7. Run linting, formatting, type checking and tests.
8. Verify previous functionality still works.
9. Generate a milestone completion report.
10. Create a logical Git commit only when authorized.

If a milestone fails its acceptance criteria, document the failure and resolve it before proceeding.

Do not push changes to a remote repository or deploy cloud infrastructure without authorization.

---

## 6. System architecture

Use a modular, service-oriented architecture with clearly defined boundaries.

Start with a modular Python backend and separate infrastructure services rather than unnecessarily creating dozens of microservices.

### Presentation layer

- Next.js
- React
- TypeScript
- Tailwind CSS
- shadcn/ui
- Recharts
- TanStack Query
- React Hook Form
- Zod

### Application layer

- Python
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic
- PostgreSQL

### Data engineering layer

- Pandas
- NumPy
- PyArrow
- Parquet
- Pandera
- DVC

### Machine learning layer

- Scikit-learn
- LightGBM
- XGBoost
- Optuna
- Joblib where appropriate

### MLOps layer

- MLflow Tracking
- MLflow Model Registry
- Prefect
- Evidently
- MinIO or compatible S3 object storage

### Monitoring layer

- Prometheus
- Grafana
- Structured application logs

### Infrastructure layer

- Docker
- Docker Compose
- GitHub Actions
- Nginx or an equivalent reverse proxy for deployment environments where necessary

### Testing layer

- Pytest
- Ruff
- Mypy
- Vitest
- React Testing Library
- Playwright
- Locust
- Dependency vulnerability scanning
- Container vulnerability scanning

Kubernetes, Kafka, Terraform, Feast and OpenTelemetry may be considered as advanced extensions after the core system is stable.

Check current official documentation and verify dependency compatibility before selecting package versions.

---

## 7. Proposed repository structure

Create a professional monorepo similar to the following.

```text
RetailOps-AI/
├── apps/
│   ├── web/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── hooks/
│   │   ├── lib/
│   │   ├── types/
│   │   └── tests/
│   └── api/
│       ├── app/
│       │   ├── core/
│       │   ├── database/
│       │   ├── modules/
│       │   │   ├── auth/
│       │   │   ├── users/
│       │   │   ├── datasets/
│       │   │   ├── forecasts/
│       │   │   ├── inventory/
│       │   │   ├── experiments/
│       │   │   ├── models/
│       │   │   ├── pipelines/
│       │   │   ├── monitoring/
│       │   │   ├── deployments/
│       │   │   └── audit/
│       │   └── main.py
│       ├── migrations/
│       └── tests/
├── ml/
│   ├── ingestion/
│   ├── validation/
│   ├── preprocessing/
│   ├── features/
│   ├── training/
│   ├── evaluation/
│   ├── inference/
│   ├── registry/
│   ├── monitoring/
│   └── retraining/
├── pipelines/
│   ├── flows/
│   ├── tasks/
│   └── deployments/
├── data/
│   ├── raw/
│   ├── interim/
│   ├── processed/
│   ├── reference/
│   └── synthetic/
├── configs/
│   ├── datasets/
│   ├── models/
│   ├── pipelines/
│   └── monitoring/
├── infrastructure/
│   ├── docker/
│   ├── prometheus/
│   ├── grafana/
│   └── nginx/
├── notebooks/
├── scripts/
├── tests/
│   ├── integration/
│   ├── contract/
│   ├── data/
│   ├── ml/
│   ├── performance/
│   └── security/
├── docs/
│   ├── architecture/
│   ├── adr/
│   ├── api/
│   ├── research/
│   ├── milestones/
│   ├── audits/
│   ├── runbooks/
│   ├── testing/
│   └── screenshots/
├── .github/
│   └── workflows/
├── .dvc/
├── docker-compose.yml
├── dvc.yaml
├── params.yaml
├── pyproject.toml
├── .env.example
├── .gitignore
├── Makefile
├── README.md
├── SECURITY.md
├── CONTRIBUTING.md
└── LICENSE
```

Adjust the structure where necessary and document significant changes.

---

## 8. Dataset selection and data governance

### Primary dataset

Use the M5 Forecasting Accuracy dataset.

Official dataset:

https://www.kaggle.com/competitions/m5-forecasting-accuracy/data

Expected source files include:

- sales_train_validation.csv
- sales_train_evaluation.csv
- calendar.csv
- sell_prices.csv

Inspect and verify the actual downloaded dataset before implementation.

Do not bypass Kaggle authentication or dataset licensing requirements.

### Development dataset profiles

Support configurable dataset profiles.

**Profile A — Smoke testing**

- Approximately 10–20 products
- One store
- Suitable for automated tests
- Very small training workload

**Profile B — MVP**

- Approximately 100–300 products
- Two stores
- CPU-friendly forecasting models
- Suitable for dashboard demonstrations

**Profile C — Extended evaluation**

- Larger product and store coverage
- Used for scalability and forecasting evaluation

**Profile D — Full dataset**

- Entire supported dataset
- Optional advanced workload
- Execute only when computational resources are available

Preserve historical chronology when selecting dataset subsets.

Use deterministic, documented product selection rather than randomly removing time-series observations.

### Dataset governance requirements

Implement:

- Dataset version identifiers
- Source provenance
- File checksums
- Dataset schemas
- Data dictionaries
- Dataset size reports
- Record counts
- Missing-value statistics
- Duplicate statistics
- Validation reports
- Transformation lineage
- DVC tracking
- Dataset licensing documentation

Store raw data immutably.

Derived data must be written into separate processed directories.

Never overwrite the original dataset.

---

## 9. Data ingestion pipeline

Create a reproducible ingestion pipeline that:

1. Accepts the supported source files.
2. Validates file integrity.
3. Records the dataset source.
4. Converts wide-format retail sales into a suitable time-series format.
5. Joins product information, store information, calendar data and selling prices.
6. Validates join cardinality.
7. Detects missing or unexpected records.
8. Produces partitioned Parquet data where appropriate.
9. Records ingestion timestamps.
10. Generates a machine-readable ingestion report.

Support idempotent execution.

Executing the same ingestion job twice must not silently duplicate the underlying dataset.

Implement transactional metadata updates and safe recovery from partially failed ingestion.

Expose ingestion status through the API.

---

## 10. Data validation and preprocessing

Use Pandera or a documented equivalent to validate:

- Required columns
- Expected data types
- Product identifiers
- Store identifiers
- Date consistency
- Duplicate observations
- Negative sales values
- Invalid price values
- Missing data
- Unexpected categories
- Join integrity
- Time-series continuity
- Sufficient historical observations

Do not automatically treat all zero-sales observations as missing data.

Do not blindly remove outliers.

Distinguish genuine promotional spikes and seasonal demand from corrupted records.

Implement separate validation outcomes:

- PASS
- PASS WITH WARNINGS
- FAIL
- QUARANTINED

Invalid datasets must not proceed to training.

Generate data validation reports containing actual evidence.

---

## 11. Feature engineering

Implement a reusable, versioned feature engineering pipeline.

### Historical features

- Lag 1
- Lag 7
- Lag 14
- Lag 28
- Rolling mean over 7 days
- Rolling mean over 14 days
- Rolling mean over 28 days
- Rolling standard deviation
- Historical sales trends

### Calendar features

- Day of week
- Month
- Week of year
- Weekend indicator
- Holiday indicator
- Event indicators
- Relevant seasonal features

### Product and store features

- Product category
- Department
- Store
- State or region
- Historical product demand
- Selling price
- Price changes

### Mandatory leakage protection

Calculate rolling historical features using appropriately shifted observations.

Only use information available at the forecast origin.

Future calendar information may be used when genuinely known in advance.

Future prices and promotional information may only be used when their availability at prediction time is explicitly supported.

Do not calculate features using actual future sales.

For multi-step forecasts, implement a consistent direct or recursive forecasting strategy and document how lag features are generated.

Use the same feature definitions for offline training and production inference.

Create automated tests that detect feature leakage and training-serving skew.

---

## 12. Machine learning methodology

### Forecasting objective

Predict future daily product demand for configurable forecast horizons.

Initial supported horizons:

- 7 days
- 14 days
- 28 days

### Baseline models

Implement:

1. Naive forecast
2. Seasonal naive forecast

All candidate models must be compared against at least one meaningful baseline.

### Primary models

Implement:

1. LightGBM forecasting model
2. XGBoost forecasting model

### Optional comparison models

- Random Forest
- SARIMA
- Additional statistical forecasting methods

Deep learning models are not mandatory for the MVP.

Do not implement LSTM or Transformer models unless there is a justified experimental objective and sufficient resources.

### Validation methodology

Use chronological time-series evaluation.

Support:

- Expanding-window validation
- Rolling-origin backtesting
- Configurable forecast horizons
- A locked final holdout test set

Do not use randomly shuffled train-test splitting for this forecasting problem.

Do not tune models against the final holdout dataset.

### Evaluation metrics

Implement:

- MAE
- RMSE
- WAPE
- RMSSE
- Forecast bias

Implement M5-specific WRMSSE only when the complete required weighting and aggregation methodology is correctly supported.

Handle zero denominators and all-zero demand series explicitly.

Report metrics at:

- Overall dataset level
- Store level
- Product category level
- Product level where statistically meaningful
- Forecast horizon level

Document limitations such as intermittent demand and cold-start products.

### Hyperparameter optimization

Use Optuna where appropriate.

Requirements:

- Configurable trial budget
- Reproducible configurations
- Time-series validation
- Experiment logging
- Early stopping where supported
- CPU and memory constraints
- No test-set leakage

Never invent benchmark improvements.

---

## 13. MLflow experiment tracking

Set up an MLflow tracking server.

Use PostgreSQL for persistent tracking metadata and MinIO or compatible object storage for artifacts.

Log the following for every training run:

- Unique run identifier
- Dataset version
- Dataset checksum
- Git commit SHA
- Feature pipeline version
- Model type
- Hyperparameters
- Random seed
- Training period
- Validation period
- Forecast horizon
- Evaluation metrics
- Training duration
- Model size
- Dependency versions
- Evaluation plots
- Model artifacts

Build a model comparison workflow.

Implement model registry capabilities:

- Registered model name
- Model version
- Source training run
- Evaluation status
- Candidate status
- Champion alias
- Challenger alias
- Approval information
- Deployment history

Use supported MLflow aliases and documented registry functionality rather than deprecated lifecycle mechanisms.

---

## 14. Model acceptance and promotion gates

Implement a configurable model validation policy.

A candidate model must pass:

1. Dataset validation.
2. Feature validation.
3. Temporal leakage tests.
4. Model serialization tests.
5. Forecast schema validation.
6. Baseline comparison.
7. Backtesting evaluation.
8. Performance regression checks.
9. Inference compatibility tests.
10. Deployment smoke tests.

Model promotion criteria must use validation or backtesting results rather than repeatedly tuning against the final holdout test set.

Suggested initial policy:

- Candidate WAPE should improve over the current champion by a configurable minimum.
- Critical product categories must not exceed an allowed degradation limit.
- Predictions must satisfy the documented output constraints.
- Model inference latency must remain within the configured operational budget.
- Model artifacts and dependencies must be verified.

These are proposed engineering gates, not guaranteed model results.

Allow the candidate to be rejected.

Keep the existing champion active when no candidate meets the acceptance criteria.

Require authorized approval for production-style model promotion in the MVP.

Record every promotion decision and its supporting evidence.

---

## 15. Prefect workflow orchestration

Implement the following workflows using Prefect.

### Pipeline 01 — Data ingestion

- Download or locate authorized source data
- Verify source integrity
- Ingest data
- Record metadata

### Pipeline 02 — Data validation

- Validate schema
- Detect data quality issues
- Generate validation report
- Approve or reject dataset version

### Pipeline 03 — Feature engineering

- Load validated data
- Generate features
- Run leakage checks
- Store feature artifacts

### Pipeline 04 — Model training

- Load approved features
- Train baseline
- Train candidate models
- Log experiments

### Pipeline 05 — Model evaluation

- Backtest candidates
- Compare metrics
- Apply quality gates
- Register eligible model

### Pipeline 06 — Forecast generation

- Load approved production model
- Generate forecasts
- Persist predictions
- Record model and dataset versions

### Pipeline 07 — Monitoring

- Collect recent observations
- Detect data drift
- Calculate available performance metrics
- Generate monitoring reports
- Create alerts

### Pipeline 08 — Retraining

- Receive approved retraining request
- Validate new data
- Train challenger models
- Evaluate models
- Register eligible candidates
- Request deployment approval

### Pipeline 09 — Deployment and rollback

- Verify approved model
- Run smoke tests
- Activate model safely
- Verify health
- Roll back when required

Every workflow must support:

- Structured logs
- Run identifiers
- Task status
- Configurable retries
- Timeouts
- Failure reporting
- Idempotency
- Artifact references
- Safe recovery
- Concurrency controls

Use an appropriate scheduling strategy for each workflow.

Prevent overlapping retraining jobs and duplicate pipeline execution.

---

## 16. FastAPI backend

Develop a modular and well-documented REST API.

Use versioned routes under `/api/v1`.

### Authentication and user management

- POST /auth/login
- POST /auth/logout
- GET /auth/me
- GET /users

### Datasets

- GET /datasets
- GET /datasets/{id}
- POST /datasets/import
- GET /datasets/{id}/validation
- GET /datasets/{id}/versions

### Forecasts

- GET /forecasts
- POST /forecasts/generate
- GET /forecasts/{id}
- GET /forecasts/summary

### Inventory

- GET /inventory
- GET /inventory/alerts
- GET /inventory/recommendations

### Experiments

- GET /experiments
- GET /experiments/{id}
- GET /experiments/compare

### Model registry

- GET /models
- GET /models/{id}
- GET /models/{id}/versions
- POST /models/{id}/approve
- POST /models/{id}/reject

### Pipelines

- GET /pipelines
- POST /pipelines/{id}/run
- GET /pipeline-runs
- GET /pipeline-runs/{id}
- GET /pipeline-runs/{id}/logs

### Monitoring

- GET /monitoring/summary
- GET /monitoring/drift
- GET /monitoring/performance
- GET /monitoring/alerts
- POST /monitoring/alerts/{id}/acknowledge

### Deployment management

- GET /deployments
- POST /deployments
- POST /deployments/{id}/rollback

### Audit

- GET /audit-logs

### Operational endpoints

- GET /health/live
- GET /health/ready
- GET /metrics

Treat this endpoint list as an initial API design.

Refine routes according to REST conventions and actual domain requirements.

Long-running training and forecasting requests must be asynchronous jobs rather than blocking HTTP requests.

Implement:

- Request validation
- Response schemas
- Pagination
- Filtering
- Sorting
- Authentication
- Authorization
- Request correlation identifiers
- Standardized error responses
- OpenAPI documentation
- Rate limiting where appropriate
- Database transaction management

---

## 17. Database architecture

Use PostgreSQL with SQLAlchemy and Alembic.

Design a normalized relational schema covering:

### Identity

- users
- roles
- permissions
- user_roles

### Retail data

- stores
- products
- product_categories
- inventory_snapshots
- supplier_lead_times

### Dataset management

- datasets
- dataset_versions
- validation_reports
- ingestion_runs

### ML operations

- experiment_references
- model_references
- model_versions
- model_evaluations

### Forecasting

- forecast_runs
- forecast_predictions
- actual_observations
- forecast_evaluations

### Pipelines

- pipeline_runs
- pipeline_events

### Monitoring

- drift_reports
- monitoring_alerts
- performance_snapshots

### Deployment

- deployments
- deployment_events
- model_approvals

### System operations

- system_settings
- audit_logs

Avoid unnecessary duplication of MLflow and Prefect metadata.

Use external identifiers and references when those systems are the authoritative source.

Define:

- Primary keys
- Foreign keys
- Unique constraints
- Check constraints
- Appropriate indexes
- UTC timestamps
- Data retention rules

Generate an ER diagram.

Test database migrations against an empty database and an existing database.

---

## 18. Inventory intelligence

Implement an inventory decision-support module.

Use demand forecasts together with:

- Current inventory
- Incoming purchase orders where available
- Supplier lead time
- Safety stock
- Reorder constraints

Provide:

- Stockout risk alerts
- Overstock risk alerts
- Reorder point calculations
- Suggested replenishment quantities
- Estimated inventory coverage

A basic reorder point methodology may use expected demand during lead time plus safety stock.

Document assumptions and limitations.

The M5 dataset is a sales forecasting dataset and does not provide all operational inventory information required by this module.

Therefore:

- Maintain inventory and supplier data separately.
- Use explicitly labeled synthetic inventory data for demonstrations.
- Never present simulated inventory savings as observed business results.
- Allow the inventory module to report insufficient data rather than generate misleading recommendations.

---

## 19. Model serving architecture

Implement model serving through a dedicated inference component.

Requirements:

- Load the approved champion model.
- Verify the model artifact and feature schema.
- Cache the loaded model in memory.
- Avoid loading the model on every request.
- Expose the active model version.
- Validate incoming inference requests.
- Reject incompatible features.
- Support batch demand forecasting.
- Maintain prediction metadata.
- Associate each prediction with its model version and forecast origin.

Support safe model replacement.

A failed deployment must not destroy the previously working model.

Implement:

- Readiness checks
- Deployment smoke tests
- Controlled model activation
- Health verification
- Rollback support

---

## 20. Production monitoring

Create three categories of monitoring.

### A. Data quality monitoring

Monitor:

- Missing values
- Invalid values
- Unexpected categories
- Schema changes
- Data freshness
- Duplicate observations
- Data ingestion delays

### B. Machine learning monitoring

Monitor:

- Feature distribution changes
- Data drift
- Prediction drift
- Forecast accuracy
- Forecast bias
- Error by store
- Error by product category
- Model age
- Prediction volume

Use Evidently or a compatible documented approach.

Distinguish between data drift, prediction drift and confirmed performance degradation.

Concept drift must not be claimed solely from feature distribution changes.

When actual sales outcomes have not arrived, explicitly display that model performance is pending evaluation.

Account for seasonality when selecting reference windows.

### C. Infrastructure monitoring

Use Prometheus and Grafana to monitor:

- API request rate
- HTTP error rate
- P50 latency
- P95 latency
- P99 latency
- CPU usage
- Memory usage
- Pipeline execution duration
- Failed pipeline runs
- Model loading failures
- Forecast generation failures

Avoid high-cardinality Prometheus labels such as raw product identifiers or request identifiers.

Create meaningful Grafana dashboards and alert rules.

---

## 21. Continuous training

Implement a controlled retraining mechanism.

Possible retraining triggers include:

- Scheduled retraining
- Sufficient newly observed data
- Confirmed performance degradation
- Sustained drift alerts
- Authorized manual request

Retraining workflow:

1. Detect or receive a trigger.
2. Validate the reason.
3. Confirm sufficient data availability.
4. Check whether another retraining job is running.
5. Create a versioned training dataset.
6. Train candidate models.
7. Compare against the champion.
8. Apply quality gates.
9. Register eligible candidates.
10. Request approval.
11. Deploy the approved candidate.
12. Verify deployment health.
13. Roll back when required.

Implement configurable cooldown periods and resource limits.

Never continuously retrain because a single unstable metric crossed a threshold.

Maintain an auditable history of all decisions.

---

## 22. Historical production simulation

Create a historical data replay engine.

This engine must allow historical sales data to arrive in chronological batches as if the system were operating on successive production dates.

Support:

- Daily replay
- Weekly replay
- Configurable starting date
- Configurable replay speed
- Pause and resume
- Deterministic replay
- Actual-versus-predicted evaluation

Demonstrate the following scenarios:

1. Normal demand.
2. Seasonal demand increase.
3. Unexpected distribution shift.
4. Data validation failure.
5. Performance degradation.
6. Candidate retraining.
7. Successful model promotion.
8. Rejected candidate model.
9. Failed deployment and rollback.

Any artificially injected changes must be documented as synthetic simulation scenarios.

Do not expose future actual sales to the forecasting pipeline before the corresponding replay timestamp.

This simulation engine is a major portfolio demonstration feature.

---

## 23. Professional frontend and UI/UX

Create a modern enterprise dashboard.

Do not design a generic student project interface.

### Visual identity

- Primary background: #F8FAFC
- Surface: #FFFFFF
- Sidebar: #0F172A
- Primary accent: #059669
- Secondary accent: #2563EB
- Main text: #0F172A
- Muted text: #64748B
- Border: #E2E8F0
- Warning: #D97706
- Error: #DC2626
- Success: #15803D

Use Inter or a suitable professional sans-serif font.

Design a light-theme content area with a dark navy sidebar.

Support optional dark mode only after the primary light theme is complete.

### Design requirements

- Consistent spacing
- Professional typography
- Clear visual hierarchy
- Minimal decorative gradients
- Accessible color contrast
- Meaningful status indicators
- Consistent chart styling
- Responsive layouts
- Keyboard navigation
- Accessible form fields
- Loading skeletons
- Empty states
- Error states
- Confirmation dialogs
- Toast notifications
- Useful tooltips

Use a single standard dashboard shell with modular tabs.

Do not create separate inconsistent layouts for every page.

### Main navigation

1. Overview
2. Demand Forecasts
3. Inventory Intelligence
4. Data Management
5. ML Pipelines
6. Experiments
7. Model Registry
8. Monitoring
9. Deployments
10. Settings

Place audit history within Settings or a dedicated authorized administration section.

---

## 24. Dashboard page requirements

### Page 01 — Overview

Display actual system information:

- Active champion model
- Latest evaluated forecast error
- Latest forecast run
- Current dataset version
- Pipeline health
- Active monitoring alerts
- Inventory alerts
- Recent deployments

Charts:

- Actual versus forecast demand
- Forecast error trend
- Pipeline execution history
- Recent model performance

### Page 02 — Demand Forecasts

Provide:

- Store selector
- Product selector
- Product category selector
- Forecast horizon selector
- Date range selector
- Actual versus predicted demand chart
- Historical demand table
- Forecast error metrics
- CSV export

Clearly distinguish historical actual values from future predicted values.

### Page 03 — Inventory Intelligence

Display:

- Current inventory
- Predicted demand
- Inventory coverage
- Stockout risk
- Overstock risk
- Suggested reorder quantity
- Supplier lead time

Clearly label simulated inventory data.

### Page 04 — Data Management

Display:

- Dataset versions
- Dataset source
- Dataset size
- Data freshness
- Validation status
- Missing values
- Duplicate records
- Dataset lineage
- Validation report details

### Page 05 — ML Pipelines

Display:

- Workflow list
- Pipeline status
- Task execution graph
- Start and finish timestamps
- Duration
- Retry counts
- Task logs
- Pipeline run history

Allow authorized users to trigger supported workflows.

### Page 06 — Experiments

Display:

- Training runs
- Model types
- Hyperparameters
- Training duration
- Dataset version
- MAE
- RMSE
- WAPE
- RMSSE
- Forecast bias

Include:

- Experiment comparison table
- Model comparison charts
- Baseline comparison
- Run details drawer

### Page 07 — Model Registry

Display:

- Registered models
- Model versions
- Champion model
- Challenger models
- Evaluation status
- Approval status
- Artifact information
- Model lineage

Provide authorized approval and rejection controls.

### Page 08 — Monitoring

Create tabs for:

- Data quality
- Data drift
- Model performance
- Infrastructure health
- Alerts

Display reference and current distributions.

Display thresholds, observation windows, sample sizes and report timestamps.

Never show misleading performance metrics for predictions that have no corresponding actual outcomes.

### Page 09 — Deployments

Display:

- Active deployment
- Model version
- Deployment history
- Health checks
- Deployment duration
- Rollback history

Provide controlled deployment and rollback actions.

### Page 10 — Settings

Include:

- Forecasting configuration
- Drift thresholds
- Retraining schedules
- Quality gates
- User management
- Role management
- Audit history
- System configuration

---

## 25. Authentication and authorization

Implement secure authentication using a documented approach suitable for the architecture.

Suggested roles:

### Administrator

- Manage users and settings.
- Approve or reject models.
- Manage deployments.
- Perform rollback.
- Access audit logs.

### ML Engineer

- Trigger pipelines.
- View experiments.
- Register candidate models.
- Request deployments.
- Inspect monitoring reports.

### Business Analyst

- View forecasts.
- View inventory recommendations.
- Export reports.
- View relevant monitoring summaries.

### Viewer

- Read permitted dashboard information.

Enforce permissions in backend APIs.

Frontend access restrictions alone are insufficient.

Implement:

- Secure password hashing
- Session expiration
- Secure authentication cookies where applicable
- CSRF protection where required
- Restricted CORS configuration
- Rate limiting
- Input validation
- Secret management
- Audit logging
- Safe error messages

Restrict direct access to MLflow, Prefect, MinIO and Grafana administrative interfaces.

Create development demo users using environment-controlled seed scripts.

Never deploy default development passwords to a public environment.

---

## 26. Docker infrastructure

Create a Docker Compose environment containing the necessary services.

Potential services:

- Next.js frontend
- FastAPI backend
- PostgreSQL
- MLflow tracking server
- MinIO
- Prefect server
- Prefect worker
- Prometheus
- Grafana

Use Compose profiles to separate the lightweight core environment from optional observability or advanced services where practical.

Requirements:

- Persistent volumes
- Health checks
- Startup dependency management
- Internal service networking
- Environment variables
- Resource limits where supported
- Non-root application containers
- Multi-stage builds
- Reproducible images
- Database migrations
- Safe restart behavior

Provide a single documented local startup command.

Avoid publicly exposing database and infrastructure administration ports.

Provide platform-compatible instructions for Windows, PowerShell, WSL2 and Linux where practical.

---

## 27. CI/CD/CT engineering

### Continuous Integration

Create GitHub Actions workflows for:

- Python linting
- Python formatting checks
- Python type checking
- Backend unit tests
- Backend integration tests
- ML pipeline tests
- Data validation tests
- Frontend linting
- Frontend type checking
- Frontend unit tests
- Production frontend build
- End-to-end tests
- Secret scanning
- Dependency scanning
- Container build verification

Use a small deterministic dataset fixture for CI.

Do not download the entire M5 dataset or train expensive models during every pull request.

### Continuous Delivery

Implement:

- Versioned application artifacts
- Docker image tagging
- Staging deployment workflow
- Deployment smoke tests
- Explicit deployment approval
- Rollback procedures

Configure actual cloud deployment only after receiving authorization.

### Continuous Training

Integrate:

- Prefect scheduling
- Monitoring-based retraining requests
- Dataset versioning
- MLflow experiment tracking
- Model evaluation
- Approval gates

Separate application releases from model releases.

Track both independently.

---

## 28. Testing strategy

Implement a comprehensive testing pyramid.

### Unit tests

Test:

- Data transformations
- Feature calculations
- Forecast metrics
- Validation rules
- Inventory calculations
- Model promotion rules
- Authorization
- Drift threshold logic

### Integration tests

Test:

- PostgreSQL integration
- MLflow integration
- Object storage integration
- Prefect workflow integration
- Model artifact retrieval
- API persistence
- Forecast generation

### Data and ML tests

Test:

- Schema violations
- Duplicate observations
- Time-series chronology
- Feature leakage
- Training-serving consistency
- Reproducibility
- Baseline comparison
- Invalid model artifacts
- Forecast output shape
- Missing features
- Zero-demand edge cases

### Frontend tests

Test:

- Dashboard rendering
- Loading states
- Empty states
- Error states
- Forms
- Filters
- Navigation
- Permissions
- Accessibility

### End-to-end tests

Verify complete user journeys:

1. User logs in.
2. User imports a dataset.
3. Dataset validation succeeds.
4. User triggers a training pipeline.
5. Experiments become available.
6. Candidate appears in the registry.
7. Authorized user approves the model.
8. Model deployment succeeds.
9. Forecasts are generated.
10. Monitoring results become visible.
11. Retraining is triggered.
12. A candidate is rejected or approved.
13. Rollback restores a previous working model.

### Failure recovery tests

Verify:

- Database unavailability
- Object storage failure
- MLflow failure
- Prefect worker failure
- Invalid dataset
- Failed training
- Duplicate pipeline request
- Invalid model deployment
- Rollback failure handling

Do not mask real failures to make tests pass.

Report actual test counts and observed failures.

---

## 29. Performance engineering

Define measurable operational targets.

Suggested initial targets for a documented local benchmark environment:

- P95 latency below 300 ms for lightweight metadata endpoints.
- P95 latency below 500 ms for supported single-request inference workloads where feasible.
- No blocking HTTP request during long-running model training.
- Predictable resource usage for the MVP dataset.
- No unbounded memory growth during replay.
- No duplicate training jobs caused by repeated requests.

Measure rather than assume these targets are achieved.

Document:

- Hardware specifications
- Dataset profile
- Model version
- Number of concurrent users
- Test duration
- Request volume
- P50, P95 and P99 latency
- Error rate
- Resource usage

Use Locust for relevant API load tests.

---

## 30. Security and reliability

Implement:

- Dependency vulnerability checks
- Secret scanning
- Container vulnerability scanning
- Backend permission tests
- Restricted administrative APIs
- Input sanitization
- Upload size limits
- File type validation
- Protection against path traversal
- Safe artifact handling
- Database backups
- Object storage backups
- Recovery documentation
- Structured audit logs

Do not deserialize arbitrary untrusted Python model artifacts.

Use trusted artifact sources and verify artifact integrity.

Prepare a threat model covering:

- Unauthorized model deployment
- Dataset poisoning
- Model artifact tampering
- Credential exposure
- Unauthorized pipeline execution
- Denial of service
- Unauthorized access to business data

Document unresolved security and production limitations.

---

## 31. Documentation requirements

Create professional technical documentation.

Required documents:

- README.md
- PROJECT_SCOPE.md
- PRODUCT_REQUIREMENTS.md
- SOFTWARE_REQUIREMENTS.md
- SYSTEM_ARCHITECTURE.md
- DATA_ARCHITECTURE.md
- ML_METHODOLOGY.md
- MLOPS_ARCHITECTURE.md
- DATASET_DOCUMENTATION.md
- DATA_CARD.md
- MODEL_CARD.md
- API_DOCUMENTATION.md
- DATABASE_DESIGN.md
- SECURITY_ARCHITECTURE.md
- THREAT_MODEL.md
- TESTING_STRATEGY.md
- DEPLOYMENT_GUIDE.md
- MONITORING_GUIDE.md
- RETRAINING_GUIDE.md
- BACKUP_AND_RECOVERY.md
- INCIDENT_RESPONSE_RUNBOOK.md
- MODEL_ROLLBACK_RUNBOOK.md
- PERFORMANCE_REPORT.md
- LIMITATIONS.md
- PORTFOLIO_CASE_STUDY.md

Include diagrams using Mermaid or another version-controlled diagram format.

Required diagrams:

1. System context diagram
2. Container architecture diagram
3. Backend component diagram
4. Data engineering pipeline
5. Feature engineering pipeline
6. Model training pipeline
7. Model registry workflow
8. Model deployment workflow
9. Monitoring architecture
10. Continuous training workflow
11. Model rollback workflow
12. Database ER diagram
13. Authentication sequence diagram
14. Forecast generation sequence diagram
15. Docker deployment architecture

Ensure all diagrams reflect the implemented system rather than an imaginary future architecture.

Distinguish proposed, implemented and optional architecture components.

---

## 32. Research and reference requirements

Use credible primary research and official technical documentation.

Starting references:

- Google Cloud MLOps architecture documentation:
  https://docs.cloud.google.com/architecture/mlops-continuous-delivery-and-automation-pipelines-in-machine-learning

- M5 Forecasting competition:
  https://www.kaggle.com/competitions/m5-forecasting-accuracy

- MLflow documentation:
  https://mlflow.org/docs/latest/

- DVC documentation:
  https://dvc.org/doc

- Prefect documentation:
  https://docs.prefect.io/

- Evidently documentation:
  https://docs.evidentlyai.com/

- LightGBM documentation:
  https://lightgbm.readthedocs.io/

- XGBoost documentation:
  https://xgboost.readthedocs.io/

- DataTalks.Club MLOps Zoomcamp:
  https://github.com/DataTalksClub/mlops-zoomcamp

Verify the current official documentation before implementation.

Research and document:

- Time-series forecasting evaluation
- Rolling-origin validation
- Retail demand forecasting
- Data leakage prevention
- Reproducible ML pipelines
- Model monitoring
- Drift detection
- Model governance
- Continuous training

Never fabricate academic references or research results.

---

## 33. Development milestones

### Milestone 00 — Project planning

Deliver:

- Project scope
- Requirements
- Architecture
- Technology decisions
- Repository structure
- Dataset strategy
- Risk register
- Development roadmap
- Acceptance criteria

### Milestone 01 — Engineering foundation

Deliver:

- Monorepo
- Python environment
- Next.js application
- Docker foundation
- PostgreSQL
- Basic FastAPI application
- CI foundation
- Health endpoints

### Milestone 02 — Data engineering

Deliver:

- Dataset ingestion
- DVC
- Schema validation
- Data preprocessing
- Data lineage
- Dataset profiles
- Automated data tests

### Milestone 03 — Machine learning

Deliver:

- Feature engineering
- Seasonal naive baseline
- LightGBM
- XGBoost
- Rolling-origin backtesting
- Evaluation reports
- Leakage prevention tests

### Milestone 04 — MLOps tracking

Deliver:

- MLflow tracking
- Artifact storage
- Experiment logging
- Model registry
- Champion and challenger management
- Model acceptance policies

### Milestone 05 — Pipeline orchestration

Deliver:

- Prefect workflows
- Training automation
- Forecasting automation
- Pipeline execution APIs
- Pipeline logging
- Failure recovery

### Milestone 06 — Backend and model serving

Deliver:

- Authentication
- Authorization
- REST APIs
- Forecast serving
- Inventory calculations
- Deployment management
- Rollback functionality

### Milestone 07 — Monitoring and retraining

Deliver:

- Evidently reports
- Prometheus
- Grafana
- Drift detection
- Historical replay
- Retraining workflow
- Alerting
- Approval gates

### Milestone 08 — Enterprise dashboard

Deliver:

- Shared dashboard design system
- Ten main dashboard pages
- Backend integration
- Loading and error states
- Responsive design
- Accessibility
- Authentication interface

### Milestone 09 — Quality assurance

Deliver:

- Comprehensive automated tests
- Performance benchmarks
- Security audit
- Failure recovery tests
- End-to-end verification
- Documentation consistency checks

### Milestone 10 — Release and portfolio

Deliver:

- Reproducible local demonstration
- Deployment instructions
- Final architecture diagrams
- Real benchmark evidence
- Portfolio screenshots
- Professional README
- Case study
- Demo video script
- Final audit report

---

## 34. Final audit scorecard

Evaluate the implemented project using the following weighted categories.

| Category | Maximum score |
|---|---:|
| Software architecture | 10 |
| Data engineering | 10 |
| ML methodology | 15 |
| Experiment tracking and model registry | 10 |
| Pipeline automation | 10 |
| Monitoring and continuous training | 15 |
| Backend engineering | 5 |
| Frontend and UI/UX | 5 |
| DevOps and deployment | 5 |
| Testing and reliability | 10 |
| Security and documentation | 5 |
| Total | 100 |

Every awarded score must reference actual evidence.

Do not award full scores for unimplemented, mocked or undocumented capabilities.

Target an evidence-based score of at least 90/100, but do not manipulate the scoring to achieve that target.

---

## 35. Portfolio presentation requirements

Prepare the final project for https://venuja.online.

### Portfolio title

RetailOps AI

### Subtitle

End-to-End Retail Demand Forecasting & MLOps Platform

### Portfolio description

A production-oriented machine learning platform for retail demand forecasting and inventory intelligence, featuring reproducible data pipelines, automated training, experiment tracking, model versioning, controlled deployments, drift detection and continuous monitoring.

Revise this description to match the final implemented capabilities.

### Required portfolio assets

- Professional project thumbnail
- Dashboard overview screenshot
- Forecasting dashboard screenshot
- Experiment comparison screenshot
- Model registry screenshot
- ML pipeline visualization
- Drift monitoring screenshot
- System architecture diagram
- MLOps lifecycle diagram
- Deployment and rollback diagram
- Demonstration video script
- Technical case study

Screenshots must use actual running application views or be explicitly marked as UI concepts.

Do not fabricate successful production deployments or business impact.

---

## 36. Definition of done

The project is portfolio-ready only when:

- The application starts using documented instructions.
- Dataset ingestion and validation are reproducible.
- Forecast models are trained using appropriate chronological evaluation.
- Baseline and candidate results are available.
- Data and model versions are traceable.
- MLflow experiments and registered models work.
- Prefect workflows execute successfully.
- The backend serves approved model forecasts.
- The frontend displays real backend information.
- Data drift monitoring works.
- Forecast performance is evaluated when actual outcomes are available.
- The historical replay engine works.
- Retraining can create a challenger model.
- Model quality gates can reject unsuitable candidates.
- Approved models can be deployed.
- A previous working model can be restored.
- Automated tests verify critical workflows.
- Security limitations are documented.
- Architecture diagrams match the implementation.
- The README supports independent project reproduction.

---

## 37. Initial execution instruction

Begin with **Milestone 00 only**.

First inspect the current working directory and determine whether the repository is empty.

Do not immediately install every dependency, download the complete dataset or generate the entire application.

Create:

1. PROJECT_SCOPE.md
2. PRODUCT_REQUIREMENTS.md
3. SYSTEM_ARCHITECTURE.md
4. MLOPS_ARCHITECTURE.md
5. DATASET_STRATEGY.md
6. TECHNOLOGY_DECISIONS.md
7. DEVELOPMENT_ROADMAP.md
8. RISK_REGISTER.md
9. ACCEPTANCE_CRITERIA.md
10. MILESTONE_00_REPORT.md

Include a proposed repository structure, architecture diagrams, technology compatibility assessment, estimated resource requirements and milestone dependencies.

Identify all assumptions and unresolved decisions.

At the end, provide:

- What was created
- Architectural decisions
- Alternatives considered
- Identified risks
- Outstanding decisions
- Milestone acceptance status
- Recommended next implementation step

Stop after Milestone 00 and request approval before beginning Milestone 01.

Do not claim that implementation has been completed when only planning documents exist.