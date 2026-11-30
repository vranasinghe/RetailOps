# Five-minute demonstration script

**Date:** 2026-11-30  
**Length:** About five minutes when read at a measured pace.  
**System:** The local console with `RETAILOPS_DEMO_MODE=true`. Do not activate or roll back the file-backed champion during the demo.

## 0:00 Opening

"This is RetailOps AI, a local forecasting platform. The numbers you will see come from the API process that is running now. The training scores in the write-up are from a synthetic smoke dataset, version b3e3c82959344c99. They are not an M5 leaderboard result, and this machine is not a production deployment."

## 0:30 Sign in

"The sign-in page offers a read-only demonstration. That button asks the API for a viewer session. The visitor password is random and is not sent to the browser. The banner says the session cannot change data or move a model alias."

Click **Enter the read-only demonstration**.

## 1:00 Overview

"Overview shows liveness, readiness, and the champion version returned by the registry. If the tracking URI is the project store, the alias is version 3. If this process was started without a tracking URI, the page says there is no champion alias. Both sentences are the API response."

## 1:45 Forecasts

"The queue form is hidden because this session cannot create a job. Loading a job id shows only rows the API has stored. History and prediction are separate series when the payload includes history. A missing job shows not_found."

## 2:30 Experiments and registry

"Experiments lists runs from MLflow. The registry page names the model and the champion version. Approval is not a button in this demonstration."

## 3:15 Monitoring

"Drift and performance stay empty or pending when the monitoring file has no report. A forecast without an actual outcome stays pending. Synthetic replay, when a report exists, is labeled synthetic."

## 4:00 Pipelines and deployments

"Pipeline requests and deployment requests are hidden. Prefect can run nine flows from the operator CLI. The deployment flow still refuses to move the champion alias. Activation and rollback are administrator calls, and they are closed while demonstration mode is on."

## 4:40 Close

"The holdout WAPE in the case study is 0.13295485140703583 on 15 synthetic series. The health-route load test in Phase 09 recorded p95 of 5 milliseconds on this laptop. Inference latency was not measured. GitHub Actions has not run, and nothing was deployed to the public site."

Stop. Do not open a shell and run `publish`, `approve`, or rollback.
