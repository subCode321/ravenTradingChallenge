# Ridge vs neural network: development folds

R² against zero, in %, on the 5 purged walk-forward folds (development data only;
the holdout is untouched). Each model uses the setting with the best mean across folds.

## 5 s horizon

| Model | Fold 1 | Fold 2 | Fold 3 | Fold 4 | Fold 5 | Mean | IC | Dir. acc. >1 bp |
|---|---|---|---|---|---|---|---|---|
| (a) ridge, base | 3.73 | 1.73 | -2.39 | -0.21 | 0.62 | **0.70** | 0.094 | 0.582 |
| (b) ridge, base + hand-made | 4.53 | 1.99 | -1.51 | -0.15 | 0.72 | **1.11** | 0.102 | 0.583 |
| (c) network, base | 4.57 | 2.20 | 0.37 | 0.11 | 0.77 | **1.60** | 0.110 | 0.583 |
| (d) network, base + hand-made | 4.99 | 2.36 | 0.36 | 0.32 | 0.90 | **1.79** | 0.119 | 0.582 |
| (e) queue imbalance, line | 5.13 | 2.10 | 0.66 | 0.54 | 0.63 | **1.81** | 0.123 | 0.585 |
| (f) queue imbalance, curve | 5.23 | 2.24 | 0.75 | 0.61 | 0.68 | **1.90** | 0.127 | 0.582 |

Differences in R² (percentage points), fold by fold:

| Comparison | Per fold | Wins | Mean ± s.e. | |
|---|---|---|---|---|
| c − a | +0.84 +0.48 +2.76 +0.32 +0.15 | 5/5 | +0.91 ± 0.48 | better |
| d − b | +0.46 +0.37 +1.87 +0.47 +0.19 | 5/5 | +0.67 ± 0.30 | better |
| c − b | +0.05 +0.21 +1.87 +0.26 +0.05 | 5/5 | +0.49 ± 0.35 | better |
| d − a | +1.25 +0.63 +2.76 +0.52 +0.29 | 5/5 | +1.09 ± 0.45 | better |
| b − a | +0.79 +0.26 +0.89 +0.06 +0.10 | 5/5 | +0.42 ± 0.18 | better |
| c − f | -0.66 -0.03 -0.39 -0.50 +0.08 | 1/5 | -0.30 ± 0.14 | worse |
| d − f | -0.24 +0.12 -0.39 -0.29 +0.22 | 2/5 | -0.12 ± 0.12 | within noise |
| f − e | +0.10 +0.14 +0.09 +0.08 +0.06 | 5/5 | +0.09 ± 0.01 | better |

Chosen settings: a: {'alpha': 42813.32398719387}; b: {'alpha': 42813.32398719387}; c: {'layers': 1, 'width': 128, 'dropout': 0.2, 'lr': 0.0003}; d: {'layers': 3, 'width': 16, 'dropout': 0.3, 'lr': 0.003}; e: {'power': 1}; f: {'power': 3}

## 30 s horizon

| Model | Fold 1 | Fold 2 | Fold 3 | Fold 4 | Fold 5 | Mean | IC | Dir. acc. >1 bp |
|---|---|---|---|---|---|---|---|---|
| (a) ridge, base | 0.15 | -0.04 | 0.13 | 0.09 | 0.10 | **0.09** | 0.035 | 0.532 |
| (b) ridge, base + hand-made | 0.26 | 0.01 | 0.15 | 0.10 | 0.11 | **0.12** | 0.039 | 0.536 |
| (c) network, base | 0.57 | -0.14 | 0.04 | 0.12 | 0.51 | **0.22** | 0.065 | 0.537 |
| (d) network, base + hand-made | 0.81 | -0.14 | -0.02 | 0.10 | 0.36 | **0.22** | 0.052 | 0.533 |
| (e) queue imbalance, line | 1.01 | 0.29 | 0.30 | 0.06 | 0.12 | **0.36** | 0.048 | 0.538 |
| (f) queue imbalance, curve | 0.93 | 0.30 | 0.29 | 0.08 | 0.11 | **0.34** | 0.049 | 0.534 |

Differences in R² (percentage points), fold by fold:

| Comparison | Per fold | Wins | Mean ± s.e. | |
|---|---|---|---|---|
| c − a | +0.42 -0.11 -0.08 +0.02 +0.42 | 3/5 | +0.13 ± 0.12 | better |
| d − b | +0.56 -0.15 -0.16 +0.01 +0.25 | 3/5 | +0.10 ± 0.14 | within noise |
| c − b | +0.32 -0.15 -0.10 +0.02 +0.40 | 3/5 | +0.10 ± 0.11 | within noise |
| d − a | +0.66 -0.10 -0.14 +0.01 +0.27 | 3/5 | +0.14 ± 0.15 | within noise |
| b − a | +0.11 +0.05 +0.02 +0.00 +0.01 | 5/5 | +0.04 ± 0.02 | better |
| c − f | -0.36 -0.45 -0.25 +0.04 +0.40 | 2/5 | -0.12 ± 0.15 | within noise |
| d − f | -0.12 -0.44 -0.31 +0.02 +0.25 | 2/5 | -0.12 ± 0.12 | within noise |
| f − e | -0.08 +0.02 -0.01 +0.02 -0.01 | 2/5 | -0.01 ± 0.02 | within noise |

Chosen settings: a: {'alpha': 379269.01907322457}; b: {'alpha': 379269.01907322457}; c: {'layers': 2, 'width': 32, 'dropout': 0.0, 'lr': 0.0003}; d: {'layers': 3, 'width': 16, 'dropout': 0.3, 'lr': 0.001}; e: {'power': 1}; f: {'power': 3}

## Checks written in DECISIONS.md before modelling

- **5 s, network (c) vs ridge (a):** wins 5/5, mean +0.91 pp. Hypothesis **survives** at 5 s.
- **30 s, network (c) vs ridge (a):** wins 3/5, mean +0.13 pp. Not a convincing 30 s win: consistent with the hypothesis.
- **5 s, beyond hand engineering:** (c) − (b) +0.49 ± 0.35 pp; (d) − (b) +0.67 ± 0.30 pp, wins 5/5.
- **30 s, beyond hand engineering:** (c) − (b) +0.10 ± 0.11 pp (within noise: the network's edge is the two effects already built by hand); (d) − (b) +0.10 ± 0.14 pp, wins 3/5 (the best network does not beat the best ridge).

## Exploratory families vs network (d) and the one-input curve (f), 5 s (DECISIONS 3, 5)

| Family | Chosen setting | Per fold (R² %) | Mean | vs (d): wins | Mean gain ± s.e. | Beats (d)? | vs (f): wins | Mean gain ± s.e. | Beats (f)? |
|---|---|---|---|---|---|---|---|---|---|
| mlp_tanh_regime | {'layers': 2, 'width': 64, 'dropout': 0.1, 'lr': 0.003} | 5.18 2.71 0.66 0.56 0.84 | **1.99** | 4/5 | +0.20 ± 0.07 | yes | 2/5 | +0.09 ± 0.10 | no |
| mlp_tanh | {'layers': 2, 'width': 32, 'dropout': 0.4, 'lr': 0.003} | 5.35 2.46 0.51 0.50 0.88 | **1.94** | 4/5 | +0.15 ± 0.06 | yes | 3/5 | +0.04 ± 0.09 | no |
| transformer | {'seq_len': 10, 'd_model': 32, 'heads': 4, 'layers': 2, 'dropout': 0.3, 'lr': 0.001} | 5.33 2.38 0.51 0.42 0.97 | **1.92** | 5/5 | +0.13 ± 0.06 | yes | 3/5 | +0.02 ± 0.10 | no |
| mlp_elu | {'layers': 3, 'width': 16, 'dropout': 0.4, 'lr': 0.003} | 5.14 2.62 0.62 0.23 0.91 | **1.90** | 4/5 | +0.12 ± 0.07 | yes | 2/5 | +0.00 ± 0.14 | no |
| rnn_raw | {'cell': 'gru', 'seq_len': 30, 'hidden': 32, 'layers': 1, 'dropout': 0.0, 'lr': 0.0003} | 5.46 2.36 0.52 0.55 0.55 | **1.89** | 3/5 | +0.10 ± 0.14 | no | 2/5 | -0.01 ± 0.08 | no |
| rnn | {'cell': 'gru', 'seq_len': 30, 'hidden': 32, 'layers': 1, 'dropout': 0.0, 'lr': 0.0003} | 5.29 2.69 0.34 0.34 0.72 | **1.88** | 3/5 | +0.09 ± 0.10 | no | 3/5 | -0.03 ± 0.15 | no |
| fine | {'d_model': 16, 'heads': 4, 'layers': 1, 'dropout': 0.1, 'lr': 0.001} | 5.32 2.12 0.52 0.43 0.90 | **1.86** | 3/5 | +0.07 ± 0.09 | no | 2/5 | -0.04 ± 0.09 | no |
| transformer_raw | {'seq_len': 10, 'd_model': 64, 'heads': 4, 'layers': 2, 'dropout': 0.3, 'lr': 0.0003} | 5.59 2.05 0.59 0.46 0.47 | **1.83** | 3/5 | +0.04 ± 0.19 | no | 1/5 | -0.07 ± 0.11 | no |
| transformer_mh | {'lr': 0.003, 'schedule': 'constant'} | 5.22 2.50 0.56 0.28 0.59 | **1.83** | 3/5 | +0.04 ± 0.10 | no | 1/5 | -0.07 ± 0.10 | no |
| mlp_silu | {'layers': 3, 'width': 16, 'dropout': 0.5, 'lr': 0.003} | 5.01 2.23 0.63 0.39 0.87 | **1.82** | 3/5 | +0.04 ± 0.07 | no | 1/5 | -0.08 ± 0.08 | no |
| mlp_gelu | {'layers': 3, 'width': 16, 'dropout': 0.4, 'lr': 0.0003} | 5.04 2.28 0.49 0.46 0.84 | **1.82** | 3/5 | +0.03 ± 0.05 | no | 2/5 | -0.08 ± 0.08 | no |
| mlp_leaky_relu | {'layers': 2, 'width': 128, 'dropout': 0.4, 'lr': 0.001} | 5.15 2.37 0.44 0.27 0.85 | **1.81** | 3/5 | +0.03 ± 0.04 | no | 2/5 | -0.09 ± 0.11 | no |
| mlp_relu | {'layers': 3, 'width': 16, 'dropout': 0.1, 'lr': 0.0003} | 5.10 2.45 0.22 0.39 0.81 | **1.79** | 3/5 | +0.00 ± 0.05 | no | 2/5 | -0.11 ± 0.13 | no |
| mlp_tanh_vs | {'layers': 3, 'width': 128, 'dropout': 0.1, 'lr': 0.001} | 5.27 1.83 -1.06 -1.83 -0.15 | **0.81** | 1/5 | -0.98 ± 0.41 | no | 1/5 | -1.09 ± 0.46 | no |

Network (d) for reference: mean 1.79%.

## Exploratory families vs network (d) and the one-input curve (f), 30 s (DECISIONS 3, 5)

| Family | Chosen setting | Per fold (R² %) | Mean | vs (d): wins | Mean gain ± s.e. | Beats (d)? | vs (f): wins | Mean gain ± s.e. | Beats (f)? |
|---|---|---|---|---|---|---|---|---|---|
| transformer_raw | {'seq_len': 10, 'd_model': 64, 'heads': 4, 'layers': 2, 'dropout': 0.3, 'lr': 0.0003} | 0.86 0.40 0.07 0.13 -0.03 | **0.29** | 4/5 | +0.06 ± 0.15 | no | 2/5 | -0.05 ± 0.06 | no |
| mlp_gelu | {'layers': 3, 'width': 16, 'dropout': 0.4, 'lr': 0.0003} | 0.85 -0.01 0.02 0.22 0.34 | **0.28** | 4/5 | +0.06 ± 0.03 | yes | 2/5 | -0.06 ± 0.11 | no |
| mlp_leaky_relu | {'layers': 3, 'width': 16, 'dropout': 0.5, 'lr': 0.0003} | 0.70 0.03 0.06 0.15 0.31 | **0.25** | 3/5 | +0.03 ± 0.05 | no | 2/5 | -0.09 ± 0.10 | no |
| mlp_relu | {'layers': 3, 'width': 16, 'dropout': 0.1, 'lr': 0.0003} | 0.70 -0.14 0.05 0.23 0.29 | **0.23** | 3/5 | +0.00 ± 0.04 | no | 2/5 | -0.12 ± 0.12 | no |
| mlp_tanh | {'layers': 1, 'width': 16, 'dropout': 0.3, 'lr': 0.001} | 0.77 0.13 -0.13 0.04 0.07 | **0.18** | 1/5 | -0.05 ± 0.09 | no | 0/5 | -0.17 ± 0.07 | no |
| mlp_silu | {'layers': 3, 'width': 32, 'dropout': 0.2, 'lr': 0.0003} | 0.37 -0.25 0.04 0.07 0.39 | **0.12** | 2/5 | -0.10 ± 0.09 | no | 1/5 | -0.22 ± 0.16 | no |
| rnn | {'cell': 'lstm', 'seq_len': 30, 'hidden': 16, 'layers': 2, 'dropout': 0.2, 'lr': 0.001} | -0.07 0.26 -0.07 -0.08 0.55 | **0.12** | 2/5 | -0.11 ± 0.22 | no | 1/5 | -0.22 ± 0.23 | no |
| rnn_raw | {'cell': 'gru', 'seq_len': 60, 'hidden': 16, 'layers': 1, 'dropout': 0.2, 'lr': 0.001} | 0.09 0.35 0.04 0.04 0.05 | **0.11** | 2/5 | -0.11 ± 0.20 | no | 1/5 | -0.23 ± 0.16 | no |
| mlp_elu | {'layers': 1, 'width': 32, 'dropout': 0.1, 'lr': 0.0003} | 0.51 -0.29 -0.14 0.09 0.36 | **0.11** | 0/5 | -0.12 ± 0.05 | no | 2/5 | -0.24 ± 0.16 | no |
| mlp_tanh_regime | {'layers': 2, 'width': 32, 'dropout': 0.1, 'lr': 0.0003} | 0.73 -0.54 0.03 0.20 0.01 | **0.08** | 2/5 | -0.14 ± 0.10 | no | 1/5 | -0.26 ± 0.16 | no |
| transformer | {'seq_len': 60, 'd_model': 16, 'heads': 2, 'layers': 1, 'dropout': 0.5, 'lr': 0.0003} | -0.01 0.28 0.01 0.07 0.04 | **0.08** | 2/5 | -0.15 ± 0.21 | no | 0/5 | -0.26 ± 0.18 | no |
| fine | {'d_model': 16, 'heads': 4, 'layers': 2, 'dropout': 0.5, 'lr': 0.0003} | 0.33 -0.19 0.00 0.06 -0.00 | **0.04** | 1/5 | -0.19 ± 0.10 | no | 0/5 | -0.30 ± 0.11 | no |

Network (d) for reference: mean 0.22%.
