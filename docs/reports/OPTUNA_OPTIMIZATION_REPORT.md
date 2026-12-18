# Phase 12 Optuna · 2026-12-18

**Synthetic experiment executed. Real M5 optimization BLOCKED.**

Seed 712. Persistent SQLite study 56f3b170f01e7379c42434b42f38e8b8a6fb2baac45b1030b7d957fe9b7731c0 in data/mlflow/phase12/studies.sqlite. The tuning command completed first. Evaluation reloaded its five trials. This is one five-trial budget. Development reruns on the same fixture do not count as additional independent evidence.

The TPE sampler used three startup trials. The median pruner compared intermediate losses after two startup trials. Each trial uses two expanding-history origins with mean daily MAE as its objective. One worker and one LightGBM thread, 180-second soft limit checked between trials and folds. A running fit can finish after the limit. Parameter bounds live in [phase12.yaml](../../configs/models/phase12.yaml). Both total estimators and training rows are bounded by configuration.

Trial | State | Mean MAE
---|---|---:
0 | Complete | 1.695121
1 | Complete | 1.821484
2 | Pruned | 2.412846 at first fold only
3 | Complete | 1.696639
4 | Complete | 1.652835

Best trial 4 used learning rate 0.08999, 14 leaves, depth 7, 71 trees, 13 minimum child samples, feature fraction 0.94453, bagging fraction 0.77687, L1 0.005413 and L2 0.006667. Full precision and per-fold MLflow run IDs are in [trials.json](phase12_synthetic/trials.json).

On the three subsequent selection origins the tuned model achieved MAE 1.695667 versus 1.722250 for the fixed LightGBM and 1.717474 for the strongest simple baseline. Absolute improvement over fixed LightGBM was 0.026582 units. This difference has no tested real-world significance. The holdout evaluates the frozen routing policy, not every trial.

## Recovery

Study identity includes implementation hashes, dataset, configuration, hardware and dependencies. Commit labels and time/trial budgets are excluded so documentation changes and a larger budget can resume the study. Budget counts attempted trials. A smaller budget than already attempted is refused. An extension reseeds TPE with seed plus prior trial count and can diverge from uninterrupted sampling. Failed fits retain errors. If no trial completes the run stops. Storage or tracking failures propagate. The regression suite injects an invalid fit, resumes without repeating completed work and then adds one trial. A Windows path containing braces exposed Optuna URL template interpolation during that test. The storage path is now escaped.

Only repeat tuning on development data. The default five trials are a smoke budget. Increase to 10–20, 30–50 or at most 100 in a separate, documented protocol if resources permit. Do not choose the budget from final errors.
