\# Decisions



\## 1. Research question and hypothesis (3 Dec 2026, before any modelling)



\*\*Question\*\* (brief §11, idea 11): can a neural network beat ridge regression at

predicting the BTCUSDT spot mid-price move over the next 5 and 30 seconds, trained

on a few days of data?



\### What I think is true



\- \*\*At 5 s, a neural network will beat ridge out of sample, by a small margin.\*\*

\- \*\*At 30 s, it will not:\*\* there is little non-linear structure there to find.



\### Why: the market mechanism



On Binance BTCUSDT spot the spread is almost always one tick, so the mid-price moves

when the queue at the best bid or best ask runs out. Queue imbalance should therefore

predict the next few seconds. My exploration suggests the relationship is not a

straight line, in two ways:



1\. \*\*It is curved.\*\* The effect is strongest when one side of the queue is nearly

&#x20;  empty and flat in the middle: an S-shape. Out of sample, a simple curve beat a

&#x20;  straight line in 18 of 23 hours at 5 s (median gain +0.2 points of R²), but in

&#x20;  only 9 of 23 at 30 s, which is no better than chance.

2\. \*\*Its strength depends on how calm the market is.\*\* The hourly correlation with

&#x20;  the next 5 s move was 0.20–0.33 in calm hours (typical 5 s move 1–2 bp) and

&#x20;  0.04–0.18 in busy ones (3.5–10 bp). When the market is calm, emptying queues

&#x20;  are what move the price; when it is busy, other order flow swamps them.



Ridge gives each input one fixed straight-line weight, so it misses both effects

unless they are engineered in by hand. A neural network can learn both from the data.



\### What I mean by "straight line" and "curve"



Both are rules that turn queue imbalance (from −1 to +1) into a predicted move:



\- \*\*Straight line:\*\* predicted move = a + b × imbalance. Doubling the imbalance

&#x20; always doubles its effect. This is the only shape ridge can draw from a single input.

\- \*\*Curve:\*\* predicted move = a + b × imbalance + c × imbalance² + d × imbalance³

&#x20; (a cubic). It can bend: nearly flat around zero and steep near ±1, the S-shape I

&#x20; saw in the data, where a nearly empty queue matters far more than a mildly uneven one.



The curve is more flexible, so it always fits the data it was fitted on at least as

well. To make the comparison fair, in each hour I fitted both rules on one half and

scored them on the other half, which neither had seen, then swapped the halves and

averaged. A rule that only bends around noise gains nothing on unseen data, so

\*\*"the curve beats the line" means it explained more of the moves in the unseen

half\*\* (higher R² against predicting zero). A neural network is, in effect, a much

more flexible curve-maker that can also combine inputs, so if even a simple curve

can't beat the line, a network has little real shape to find.



\### Features (fixed now, before modelling)



Every feature uses only data received up to the prediction time. Moves are in bp.



\*\*Base set\*\*: each has a market story:



| Feature | Definition | Why it might predict |

|---|---|---|

| Queue imbalance | (bid size − ask size) / (bid size + ask size) at the best quote, spot | The thinner side is eaten first |

| Depth imbalance | Same, summed over the top 10 levels, spot | Liquidity just behind the best quote |

| Order-flow imbalance, w = 5 s, 30 s | Net change in best bid/ask size over the last w seconds (Cont et al.), scaled by depth | The stream of changes vs the snapshot |

| Trade flow, w = 5 s, 30 s | Signed spot taker volume / total volume, last w seconds | Aggressive buying or selling pressure |

| Perp move, 1 s | Perp mid move over the last second | Leveraged traders may move first |

| Bybit perp move, 1 s | Bybit perp mid move over the last second | Another venue may move first |

| Perp–spot gap | Perp/spot price gap minus its 5-minute average | A gap tends to close |

| Spot move, w = 5 s, 30 s | Spot mid move over the last w seconds | Short-term momentum or reversal |

| `ts\_delta(spot, w)`, w = 10 s, 60 s, 300 s | Spot mid move over the last w seconds | Momentum or reversal at three time scales |

| `ts\_zscore(spot, w)`, w = 10 s, 60 s, 300 s | (spot mid − its w-second mean) / its w-second std, std floored at 1 bp | How stretched the price is, at three time scales |

| Volatility, 30 s | Root-sum-square of 1 s spot moves over the last 30 s | How busy the market is |



That is 19 base features.



\*\*Why several windows instead of one:\*\* different traders react on different time

scales, from algorithms in seconds to people over minutes. Rather than pick one window

by testing several on the same data, which would flatter the winner, I give both models

a few windows chosen in advance (5 s and 30 s, matching the two horizons, for order

flow, trade flow and spot moves; 10 s, 60 s and 300 s, spaced evenly on a log scale,

for `ts\_delta` and `ts\_zscore`) and let validation decide how much each matters.

Some of these overlap (the 30 s spot move sits between `ts\_delta` at 10 s and 60 s);

ridge's penalty handles overlapping inputs. A 300 s window needs 5 minutes of history,

so the first 5 minutes after any gap in the data get no prediction.



\*\*Hand-made non-linear terms\*\* (added on top of the base set):



| Feature | Definition | Why |

|---|---|---|

| Curved imbalance | (queue imbalance)³ | The S-shape: strongest at the extremes |

| Imbalance per movement | queue imbalance / (1 + volatility over 30 s) | Queues matter more when the market is calm |



\### The test: two feature sets × two models



|  | Base set | Base + hand-made terms |

|---|---|---|

| \*\*Ridge\*\* | (a) | (b) |

| \*\*Neural network\*\* | (c) | (d) |



Same data, same validation folds, and the same tuning budget for each model

(20 settings each: ridge's penalty; the network's size, dropout and learning rate).



\### What would convince me I am wrong



Scored on 5 purged walk-forward validation folds before the holdout, using R² against

zero and the information coefficient (brief §5.1). "Within noise" means the mean

difference across folds is smaller than its standard error.



\- \*\*At 5 s:\*\* the network (c) fails to beat ridge (a) in at least 4 of 5 folds, or

&#x20; its mean gain is zero or negative. Then a few days of data is not enough for a

&#x20; network to learn even the structure I found.

\- \*\*At 30 s:\*\* the network beats ridge in at least 4 of 5 folds, by more than its

&#x20; gain at 5 s. Then there is structure at 30 s that my exploration missed.

\- \*\*Does the network add anything beyond my engineering?\*\* If ridge with the

&#x20; hand-made terms (b) matches the network (c) within noise, the network's edge is

&#x20; only the two effects I already built by hand. If the network on everything (d)

&#x20; doesn't beat (b), the best ridge is as good as the best network.



The holdout is evaluated once, at the end, as the final check.



\### Evidence this is based on



`python -m research.explore\_shapes` on 23 complete hours (2 Dec 17:00 to 3 Dec

15:00 UTC), early in the capture and well before the holdout: for each hour, a

straight line, a curve and a queue-size interaction were fitted on one half and

scored on the other half, with a purge between halves.

