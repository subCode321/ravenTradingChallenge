"""Ridge and network share folds and scores; the network's settings are fixed; the 2x2 report reads both."""

import json

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("torch")

from research import compare, nn, ridge  # noqa: E402
from research.features import BASE, HANDMADE


def _frame(n=6000, seed=0):
    rng = np.random.default_rng(seed)
    d = pd.DataFrame(rng.normal(size=(n, len(BASE) + len(HANDMADE) + 1)), columns=BASE + HANDMADE + ["spot_move_1"])
    d["y5"] = 1.5 * (d.queue_imb ** 2 - 1) + rng.normal(scale=1.0, size=n)   # a curve with no straight-line part
    d["y30"] = rng.normal(size=n)                                # nothing to find
    d["t"] = np.arange(n)
    return d


def test_settings_are_fixed_and_distinct():
    a, b = nn.settings(), nn.settings()
    assert a == b and len(a) == 20
    assert len({json.dumps(s, sort_keys=True) for s in a}) == 20


def test_both_models_find_a_curved_signal_and_nothing_in_noise():
    d = _frame()
    r = ridge.evaluate(d, BASE, 5)
    n = nn.evaluate(d, BASE, 5, nn.settings()[2:4], log=lambda *_: None)
    best = lambda res: res["grid"][res["chosen"]]["mean_r2_zero"]
    assert best(r) < 0.02 and best(n) > 0.3                      # a line can't see it; the network can
    noise = ridge.evaluate(d, BASE, 30)
    assert best(noise) < 0.01
    assert [f["test_rows"] for f in r["folds"]] == [f["test_rows"] for f in n["folds"]]


def test_compare_reads_results(tmp_path):
    d = _frame(3000)
    for h in (5, 30):
        for key, m in compare.MODELS.items():
            res = (ridge.evaluate(d, BASE, h) if key in "ab"
                   else nn.evaluate(d, BASE, h, nn.settings()[:1], log=lambda *_: None))
            (tmp_path / f"{m}_y{h}.json").write_text(json.dumps(res))
    text = compare.run(tmp_path)
    assert "5 s horizon" in text and "30 s horizon" in text and "Hypothesis" in text


def test_deep_families_run_and_score_identical_rows():
    from research import deep
    d = _frame(2500)
    d["t"] = np.arange(len(d))
    tiny = {"mlp_gelu": {"layers": 1, "width": 8, "dropout": 0.4, "lr": 3e-3},
            "rnn": {"cell": "lstm", "seq_len": 10, "hidden": 8, "layers": 2, "dropout": 0.2, "lr": 3e-3},
            "transformer": {"seq_len": 10, "d_model": 16, "heads": 2, "layers": 1, "dropout": 0.1, "lr": 3e-3}}
    tests = []
    for fam, cfg in tiny.items():
        r = deep.evaluate(d, fam, 5, [cfg], log=lambda *_: None)
        assert np.isfinite(r["grid"][0]["mean_r2_zero"])
        tests.append([f["test_rows"] for f in r["folds"]])
    assert tests[0] == tests[1] == tests[2]
    assert len(deep.settings("rnn")) == len(deep.settings("transformer")) == 20


def test_sequence_rows_need_a_gap_free_history():
    from research.deep import sequence_ok
    t = np.array([0, 1, 2, 3, 10, 11, 12, 13, 14])
    assert sequence_ok(t, 3).tolist() == [False, False, True, True, False, False, True, True, True]


def test_raw_twins_use_raw_inputs_and_the_same_settings():
    from research import deep
    from research.features import RAW
    assert deep.settings("rnn_raw") == deep.settings("rnn")
    assert deep.settings("transformer_raw") == deep.settings("transformer")
    d = _frame(1500)
    cfg = {"cell": "gru", "seq_len": 10, "hidden": 8, "layers": 1, "dropout": 0.0, "lr": 3e-3}
    r = deep.evaluate(d, "rnn_raw", 5, [cfg], log=lambda *_: None)
    assert r["features"] == RAW and np.isfinite(r["grid"][0]["mean_r2_zero"])


def test_reference_models_and_importance_find_the_one_input_that_matters():
    from research import importance, reference
    from research.features import BASE, HANDMADE
    d = _frame(4000)
    d["y5"] = 2 * d.queue_imb + np.random.default_rng(1).normal(size=len(d))
    e = reference.evaluate(d, "e", 5)
    assert e["grid"][0]["mean_r2_zero"] > 0.4
    feats = BASE + HANDMADE
    X = d[feats].to_numpy(float)
    te = np.arange(3000, 4000)
    beta = np.zeros(len(feats)); beta[feats.index("queue_imb")] = 2.0
    drops = importance._shuffle_scores(X, te, d.y5.to_numpy()[te], lambda Xf: Xf[te] @ beta,
                                       np.random.default_rng(0))
    top = max((k for k in drops if k != "_base"), key=lambda k: np.mean(drops[k]))
    assert top in ("queue_imb", "imbalance group")
    assert abs(np.mean(drops["vol_30"])) < 1e-9


def test_regime_measure_looks_only_backwards():
    from research.regime import add_regime_columns, buckets
    d = _frame(5000)
    d["vol_30"] = np.abs(d["vol_30"])
    a = add_regime_columns(d)
    d2 = d.copy()
    d2.loc[d2.t > 3000, "vol_30"] *= 50                      # change only the future
    b = add_regime_columns(d2)
    keep = a.t <= 3000
    assert np.allclose(a.loc[keep, "rv_15m"], b.loc[keep, "rv_15m"])
    assert not np.allclose(a.loc[~keep, "rv_15m"], b.loc[~keep, "rv_15m"])
    assert buckets(np.array([0.1, 1.5, 9.0]), np.array([1.0, 2.0])).tolist() == [0, 1, 2]


def test_multihorizon_labels_and_training():
    from research import multihorizon as mh
    rng = np.random.default_rng(3)
    d = _frame(2500)
    L = np.cumsum(rng.normal(size=len(d) + 20))
    d["spot_move_1"] = np.diff(L, prepend=0)[: len(d)]
    d["y5"] = L[5: len(d) + 5] - L[: len(d)]
    d = d.drop(index=range(1200, 1203)).reset_index(drop=True)          # a gap
    Y = mh.horizon_targets(d)
    t = d.t.to_numpy()
    for j, k in enumerate(mh.HORIZONS_MH):
        ok = ~np.isnan(Y[:, j])
        assert np.allclose(Y[ok, j], L[t[ok] + k] - L[t[ok]])
        assert np.isnan(Y[np.searchsorted(t, 1199 - 8), j]) == (k >= 9)   # needs the missing seconds
    r = mh.evaluate(d, mh.settings()[1:2], log=lambda *_: None)
    assert np.isfinite(r["grid"][0]["mean_r2_zero"]) and r["grid"][0]["fit"][0]["checks"] >= 1
    assert abs(mh.WEIGHTS.sum() - 1) < 1e-12 and np.all(np.diff(mh.WEIGHTS) < 0)


def test_vol_scaled_fit_rescales_predictions():
    from research import combine
    from research.regime import add_regime_columns
    d = _frame(3000)
    d["vol_30"] = np.abs(d["vol_30"]) + 1
    d = add_regime_columns(d)
    d["y5"] = 2 * d.queue_imb * np.maximum(d.rv_15m, 0.5) + np.random.default_rng(2).normal(size=len(d))
    r = combine.f_vs(d.dropna(subset=["y5"]), 5)
    assert r["grid"][0]["mean_r2_zero"] > 0.3            # a move that does scale with volatility is found


def test_fine_model_runs_on_sequence_plus_vector():
    from research import fine
    from research.features_fine import fine_columns
    rng = np.random.default_rng(4)
    d = _frame(1500)
    for c in fine_columns():
        d[c] = rng.normal(size=len(d)).astype("float32")
    d["y5"] = 2 * d["b19_qi"] + rng.normal(size=len(d))          # signal in the latest bucket
    cfg = {"d_model": 16, "heads": 2, "layers": 1, "dropout": 0.1, "lr": 3e-3}
    res, preds, test_t = fine.evaluate(d, 5, [cfg], log=lambda *_: None)
    assert res["grid"][0]["mean_r2_zero"] > 0.3 and len(preds) == 5 and len(test_t[0]) == len(preds[0])


def test_holdout_scoring_fits_on_development_and_scores_holdout(tmp_path):
    from research import holdout as H
    d = _frame(3000)
    d["vol_30"] = np.abs(d["vol_30"]) + 1
    d["y5"] = 1.5 * d.queue_imb + np.random.default_rng(5).normal(size=len(d))
    dev, hold = d.iloc[:2400].copy(), d.iloc[2400:].copy()
    mlp = {"layers": 1, "width": 8, "dropout": 0.0, "lr": 3e-3}
    params = {"ridge_a": {"alpha": 1.0}, "ridge_b": {"alpha": 1.0}, "nn_c": mlp, "nn_d": mlp,
              "deep_mlp_tanh": mlp, "deep_mlp_tanh_regime": mlp,
              "deep_transformer": {"seq_len": 10, "d_model": 16, "heads": 2, "layers": 1, "dropout": 0.1, "lr": 3e-3}}
    for m, p in params.items():
        (tmp_path / f"{m}_y5.json").write_text(json.dumps({"grid": [{"params": p}], "chosen": 0}))
    preds, y, t = H.predict_all(dev, hold, 5, tmp_path, log=lambda *_: None)
    assert set(preds) == set(H.FROZEN) and t.min() >= hold.t.min()
    assert len(y) == hold.y5.notna().sum()                           # every labelled holdout row is scored
    assert all(np.isfinite(p).all() and len(p) == len(y) for p in preds.values())
    assert np.corrcoef(preds["ref_e"], y)[0, 1] > 0.5
    pt, lo, hi = H.block_bootstrap_diff(y, preds["ref_e"], np.zeros_like(y), t, np.random.default_rng(0))
    assert pt > 0 and lo <= pt <= hi
