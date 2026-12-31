# Model card - 14-day purchase propensity (DS)

Numbers below are from `results/metrics.json` (`propensity`) at the time of writing; the README is the
generated source of truth.

| | |
|---|---|
| **Purpose** | Rank users active in the last 28 days by their probability of ordering in the next 14 days, so CRM contacts fewer people and reaches most buyers |
| **Unit / population** | User, at a weekly snapshot; users with any session in the 28 days up to the snapshot |
| **Label** | 1 if the user places an order on days t+1 .. t+14 |
| **Features (20)** | 28-day and 7-day activity counts (sessions, page views, engagement minutes, item views, carts, checkouts, searches, promo clicks), order history before t, recency (days since last visit / first visit / last order), last device and channel |
| **Algorithm** | `HistGradientBoostingClassifier` (scikit-learn), log-transformed counts, one-hot categories; chosen over logistic regression by PR-AUC on the snapshot of 2020-12-20, fitted on earlier snapshots. The January weeks played no part in the choice |
| **Training data** | 7 snapshots 2020-11-15 .. 2020-12-20 (438,845 user-snapshots, 0.35% positive) |
| **Test data** | 3 snapshots 2021-01-03 .. 2021-01-17 (260,261 user-snapshots, 0.14% positive). Time-based split: no training label window overlaps the test period |
| **Final model** | Refit on all 10 labelled snapshots, artifact `models/propensity_model.joblib`, served by `api/` |

## Performance on the January test snapshots

| Model | ROC-AUC | PR-AUC | Top-10% lift | Buyers in top 10% | Buyers in top 20% |
|---|---|---|---|---|---|
| Rule (no model) | 0.838 | 0.016 | 7.5x | 75% | 77% |
| Logistic regression | 0.908 | 0.023 | 7.5x | 75% | 86% |
| **Gradient boosting** | **0.913** | **0.024** | 7.4x | 74% | **89%** |

**Reading it honestly.** In the top decile the model is no better than the rule: both find the obvious
buyers (recent carts and checkouts). The model earns its place in deciles 2-3, where it finds buyers the rule
misses - 89% of buyers in the top 20% against 77% (95% interval of the difference: 8 to 17 points, resampling users). PR-AUC looks small because only 0.14% of users buy in a
January fortnight; it is 17x the base rate.

## Most important features (permutation importance, drop in PR-AUC)

Engagement minutes (28 d), days since last visit, item views (28 d), last channel, sessions in the last 7 days.
Carts and checkouts matter less than expected because their information is already in engagement and views.

## Limitations and risks

- **Seasonal drift.** Trained mostly on holiday weeks (0.35% positive) and tested on January (0.14%):
  scores are **over-calibrated** in January (top decile scores 1.5% on average, 1.0% actually bought).
  Use the score to **rank**, not as a probability, until it is recalibrated on non-holiday weeks.
- **Three months of history.** "Orders before" and "days since last order" are truncated at 2020-11-01.
- **Obfuscated sample.** Half of purchase sessions miss cart/checkout events, which weakens those features.
- **Correlation, not uplift.** A high score means a user is likely to buy, not that a message will change
  that. Any campaign must keep a random holdout to measure incremental orders.

## Monitoring (if it went live)

Weekly: score distribution vs the training snapshots, top-20% recall on the latest labelled week, and
calibration by decile. Retrain monthly, and before the next holiday season.
