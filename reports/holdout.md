# Holdout results (scored once)

Holdout: 2026-12-05 19:00:00 to 2026-12-06 13:30:00 UTC. Each model was re-fitted on all development rows with the setting chosen on the development folds, then scored here once.

## 5 s horizon (66,218 rows)

| Model | R² vs zero % | IC | Dir. acc. >1 bp | RMSE bp |
|---|---|---|---|---|
| (a) ridge, base | 1.07 | 0.108 | 0.564 | 4.53 |
| (b) ridge, base + hand-made | 1.15 | 0.110 | 0.565 | 4.53 |
| (c) network, base | 1.10 | 0.106 | 0.565 | 4.53 |
| (d) network, base + hand-made | 1.08 | 0.105 | 0.562 | 4.53 |
| (e) queue imbalance, line | 1.05 | 0.102 | 0.563 | 4.53 |
| (f) queue imbalance, curve | 1.05 | 0.103 | 0.559 | 4.53 |
| tanh network + regime inputs | 0.49 | 0.089 | 0.551 | 4.55 |
| Transformer | 0.99 | 0.103 | 0.559 | 4.53 |
| B: average of (f), tanh network, Transformer | 1.14 | 0.108 | 0.562 | 4.53 |

Differences in R² (percentage points), 90% block-bootstrap interval:

| Comparison | Difference | 90% interval |
|---|---|---|
| (c) network, base − (a) ridge, base | +0.04 | -0.02 to +0.09 |
| (d) network, base + hand-made − (b) ridge, base + hand-made | -0.06 | -0.14 to -0.00 |
| (d) network, base + hand-made − (f) queue imbalance, curve | +0.03 | -0.07 to +0.15 |
| (f) queue imbalance, curve − (e) queue imbalance, line | +0.01 | -0.05 to +0.05 |
| Transformer − (f) queue imbalance, curve | -0.07 | -0.18 to +0.06 |
| tanh network + regime inputs − (f) queue imbalance, curve | -0.56 | -0.76 to -0.34 |
| B: average of (f), tanh network, Transformer − (f) queue imbalance, curve | +0.09 | +0.03 to +0.16 |

## 30 s horizon (66,168 rows)

| Model | R² vs zero % | IC | Dir. acc. >1 bp | RMSE bp |
|---|---|---|---|---|
| (a) ridge, base | -0.18 | 0.040 | 0.494 | 10.87 |
| (b) ridge, base + hand-made | -0.13 | 0.044 | 0.500 | 10.87 |
| (c) network, base | -0.85 | 0.009 | 0.503 | 10.91 |
| (d) network, base + hand-made | -0.64 | 0.021 | 0.503 | 10.90 |
| (e) queue imbalance, line | -0.06 | 0.041 | 0.518 | 10.87 |
| (f) queue imbalance, curve | -0.09 | 0.041 | 0.513 | 10.87 |
| tanh network + regime inputs | -0.22 | 0.046 | 0.506 | 10.87 |
| Transformer | -0.47 | 0.054 | 0.516 | 10.89 |
| B: average of (f), tanh network, Transformer | -0.15 | 0.053 | 0.515 | 10.87 |

Differences in R² (percentage points), 90% block-bootstrap interval:

| Comparison | Difference | 90% interval |
|---|---|---|
| (c) network, base − (a) ridge, base | -0.67 | -0.89 to -0.40 |
| (d) network, base + hand-made − (b) ridge, base + hand-made | -0.50 | -0.67 to -0.30 |
| (d) network, base + hand-made − (f) queue imbalance, curve | -0.55 | -0.75 to -0.32 |
| (f) queue imbalance, curve − (e) queue imbalance, line | -0.03 | -0.06 to -0.00 |
| Transformer − (f) queue imbalance, curve | -0.39 | -0.79 to -0.06 |
| tanh network + regime inputs − (f) queue imbalance, curve | -0.13 | -0.48 to +0.17 |
| B: average of (f), tanh network, Transformer − (f) queue imbalance, curve | -0.06 | -0.23 to +0.09 |
