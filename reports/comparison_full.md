# Ridge vs neural network: development folds

R² against zero, in %, on the 5 purged walk-forward folds (development data only;
the holdout is untouched). Each model uses the setting with the best mean across folds.

## 5 s horizon

| Model | Fold 1 | Fold 2 | Fold 3 | Fold 4 | Fold 5 | Mean | IC | Dir. acc. >1 bp |
|---|---|---|---|---|---|---|---|---|
| (a) ridge, base | -0.30 | 0.82 | 0.75 | 0.28 | 0.45 | **0.40** | 0.067 | 0.542 |
| (b) ridge, base + hand-made | -0.05 | 0.98 | 0.86 | 0.30 | 0.49 | **0.52** | 0.072 | 0.544 |
| (c) network, base | 0.22 | 1.14 | 0.92 | 0.25 | 0.39 | **0.58** | 0.074 | 0.544 |
| (d) network, base + hand-made | 0.36 | 1.22 | 0.95 | 0.22 | 0.44 | **0.64** | 0.077 | 0.544 |
| (e) queue imbalance, line | 0.59 | 1.04 | 0.85 | 0.20 | 0.21 | **0.58** | 0.073 | 0.545 |
| (f) queue imbalance, curve | 0.67 | 1.04 | 0.88 | 0.22 | 0.23 | **0.61** | 0.075 | 0.545 |

Differences in R² (percentage points), fold by fold:

| Comparison | Per fold | Wins | Mean ± s.e. | |
|---|---|---|---|---|
| c − a | +0.52 +0.33 +0.17 -0.03 -0.07 | 3/5 | +0.19 ± 0.11 | better |
| d − b | +0.42 +0.23 +0.08 -0.08 -0.05 | 3/5 | +0.12 ± 0.09 | better |
| c − b | +0.27 +0.16 +0.06 -0.05 -0.10 | 3/5 | +0.07 ± 0.07 | within noise |
| d − a | +0.67 +0.40 +0.20 -0.06 -0.02 | 3/5 | +0.24 ± 0.14 | better |
| b − a | +0.25 +0.17 +0.11 +0.02 +0.03 | 5/5 | +0.12 ± 0.04 | better |
| c − f | -0.45 +0.10 +0.04 +0.03 +0.16 | 4/5 | -0.02 ± 0.11 | within noise |
| d − f | -0.30 +0.17 +0.07 -0.00 +0.21 | 3/5 | +0.03 ± 0.09 | within noise |
| f − e | +0.08 +0.01 +0.02 +0.02 +0.02 | 5/5 | +0.03 ± 0.01 | better |

Chosen settings: a: {'alpha': 127427.49857031321}; b: {'alpha': 127427.49857031321}; c: {'layers': 1, 'width': 128, 'dropout': 0.2, 'lr': 0.0003}; d: {'layers': 1, 'width': 128, 'dropout': 0.2, 'lr': 0.0003}; e: {'power': 1}; f: {'power': 3}

## 30 s horizon

| Model | Fold 1 | Fold 2 | Fold 3 | Fold 4 | Fold 5 | Mean | IC | Dir. acc. >1 bp |
|---|---|---|---|---|---|---|---|---|
| (a) ridge, base | -0.00 | 0.21 | 0.13 | -0.05 | 0.18 | **0.09** | 0.030 | 0.512 |
| (b) ridge, base + hand-made | 0.01 | 0.24 | 0.16 | -0.03 | 0.19 | **0.11** | 0.033 | 0.514 |
| (c) network, base | 0.01 | 0.04 | 0.16 | -0.04 | 0.02 | **0.04** | 0.026 | 0.513 |
| (d) network, base + hand-made | 0.02 | 0.12 | 0.09 | 0.01 | -0.02 | **0.04** | 0.018 | 0.511 |
| (e) queue imbalance, line | 0.15 | 0.08 | 0.24 | 0.09 | 0.01 | **0.12** | 0.030 | 0.521 |
| (f) queue imbalance, curve | 0.15 | 0.11 | 0.26 | 0.10 | 0.01 | **0.13** | 0.031 | 0.522 |

Differences in R² (percentage points), fold by fold:

| Comparison | Per fold | Wins | Mean ± s.e. | |
|---|---|---|---|---|
| c − a | +0.01 -0.17 +0.04 +0.01 -0.17 | 3/5 | -0.06 ± 0.05 | worse |
| d − b | +0.01 -0.13 -0.06 +0.05 -0.21 | 2/5 | -0.07 ± 0.05 | worse |
| c − b | +0.00 -0.21 +0.00 -0.01 -0.17 | 2/5 | -0.08 ± 0.05 | worse |
| d − a | +0.02 -0.09 -0.03 +0.06 -0.21 | 2/5 | -0.05 ± 0.05 | worse |
| b − a | +0.01 +0.03 +0.03 +0.01 +0.01 | 5/5 | +0.02 ± 0.01 | better |
| c − f | -0.13 -0.07 -0.10 -0.15 +0.01 | 1/5 | -0.09 ± 0.03 | worse |
| d − f | -0.13 +0.01 -0.17 -0.09 -0.03 | 1/5 | -0.08 ± 0.03 | worse |
| f − e | -0.00 +0.03 +0.02 +0.01 -0.00 | 3/5 | +0.01 ± 0.01 | better |

Chosen settings: a: {'alpha': 379269.01907322457}; b: {'alpha': 379269.01907322457}; c: {'layers': 2, 'width': 16, 'dropout': 0.0, 'lr': 0.0003}; d: {'layers': 1, 'width': 16, 'dropout': 0.1, 'lr': 0.0003}; e: {'power': 1}; f: {'power': 3}

## Checks written in DECISIONS.md before modelling

- **5 s, network (c) vs ridge (a):** wins 3/5, mean +0.19 pp. Hypothesis **rejected** at 5 s.
- **30 s, network (c) vs ridge (a):** wins 3/5, mean -0.06 pp. Not a convincing 30 s win: consistent with the hypothesis.
- **5 s, beyond hand engineering:** (c) − (b) +0.07 ± 0.07 pp (within noise: the network's edge is the two effects already built by hand); (d) − (b) +0.12 ± 0.09 pp, wins 3/5.
- **30 s, beyond hand engineering:** (c) − (b) -0.08 ± 0.05 pp; (d) − (b) -0.07 ± 0.05 pp, wins 2/5 (the best network does not beat the best ridge).

## Exploratory families vs network (d) and the one-input curve (f), 5 s (DECISIONS 3, 5)

| Family | Chosen setting | Per fold (R² %) | Mean | vs (d): wins | Mean gain ± s.e. | Beats (d)? | vs (f): wins | Mean gain ± s.e. | Beats (f)? |
|---|---|---|---|---|---|---|---|---|---|
| mlp_tanh | {'layers': 1, 'width': 32, 'dropout': 0.2, 'lr': 0.001} | 0.45 1.05 0.97 0.26 0.46 | **0.64** | 4/5 | +0.00 ± 0.04 | no | 4/5 | +0.03 ± 0.07 | no |
| mlp_tanh_regime | {'layers': 3, 'width': 64, 'dropout': 0.3, 'lr': 0.0003} | 0.46 1.08 0.89 0.33 0.38 | **0.63** | 2/5 | -0.01 ± 0.05 | no | 4/5 | +0.02 ± 0.06 | no |
| transformer | {'seq_len': 10, 'd_model': 32, 'heads': 2, 'layers': 2, 'dropout': 0.1, 'lr': 0.0003} | 0.49 1.03 0.87 0.17 0.27 | **0.57** | 1/5 | -0.07 ± 0.06 | no | 1/5 | -0.04 ± 0.04 | no |

Network (d) for reference: mean 0.64%.

## Exploratory families vs network (d) and the one-input curve (f), 30 s (DECISIONS 3, 5)

| Family | Chosen setting | Per fold (R² %) | Mean | vs (d): wins | Mean gain ± s.e. | Beats (d)? | vs (f): wins | Mean gain ± s.e. | Beats (f)? |
|---|---|---|---|---|---|---|---|---|---|
| mlp_tanh | {'layers': 3, 'width': 32, 'dropout': 0.5, 'lr': 0.0003} | 0.02 0.02 0.25 -0.00 -0.01 | **0.05** | 3/5 | +0.01 ± 0.04 | no | 0/5 | -0.07 ± 0.02 | no |
| transformer | {'seq_len': 60, 'd_model': 16, 'heads': 2, 'layers': 1, 'dropout': 0.3, 'lr': 0.0003} | -0.01 0.08 0.22 -0.06 0.00 | **0.05** | 2/5 | +0.00 ± 0.03 | no | 0/5 | -0.08 ± 0.03 | no |
| mlp_tanh_regime | {'layers': 2, 'width': 64, 'dropout': 0.4, 'lr': 0.0003} | 0.00 0.02 0.21 0.01 -0.03 | **0.04** | 1/5 | -0.00 ± 0.03 | no | 0/5 | -0.08 ± 0.02 | no |

Network (d) for reference: mean 0.04%.
