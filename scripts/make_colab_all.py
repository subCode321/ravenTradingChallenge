"""Write notebooks/colab_all.ipynb: every model run after the feature build, in one Colab notebook.

    python scripts/make_colab_all.py

The laptop only builds the two feature files (it has the raw capture); everything else runs here
on a GPU, ordered by importance. Each step saves its results to My Drive/raven/results as it
finishes, so a disconnect loses at most the step in progress.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = ["__init__.py", "data.py", "split.py", "metrics.py", "features.py", "ridge.py", "nn.py", "deep.py",
           "reference.py", "regime.py", "multihorizon.py", "features_fine.py", "fine.py", "combine.py",
           "compare.py", "importance.py"]
F, R = '--features "$DIR"', '"$DIR/results"'

ESSENTIAL = [
    ("Transformer (needed for B and the holdout)", f"!python -m research.deep --family transformer {F} --out {R}"),
    ("(a)/(b) ridge", f"!python -m research.ridge {F} --out {R}"),
    ("(e)/(f) reference models", f"!python -m research.reference {F} --out {R}"),
    ("(c)/(d) networks", f"!python -m research.nn {F} --out {R}"),
    ("tanh network", f"!python -m research.deep --family mlp_tanh {F} --out {R}"),
    ("tanh network + regime inputs", f"!python -m research.deep --family mlp_tanh_regime {F} --out {R}"),
    ("B: the average", f"!python -m research.combine {F} --results {R}"),
    ("Comparison table", f'!python -m research.compare --results {R} --out "$DIR/comparison.md"'),
]
EXTRA = [
    ("Permutation importance", f'!python -m research.importance {F} --results {R} --out "$DIR"'),
    ("Regime buckets", f"!python -m research.regime {F} --out {R}"),
    ("RNN", f"!python -m research.deep --family rnn {F} --out {R}"),
    ("Raw-return RNN and Transformer", f"!python -m research.deep --family rnn_raw --family transformer_raw {F} --out {R}"),
    ("Other activations", f"!python -m research.deep --family mlp_relu --family mlp_leaky_relu --family mlp_gelu "
                          f"--family mlp_elu --family mlp_silu {F} --out {R}"),
    ("Multi-horizon decoder", f"!python -m research.multihorizon {F} --out {R}"),
    ("100 ms model (C) and B2", f"!python -m research.fine {F} --out {R}\n!python -m research.fine --b2 {F} --out {R}"),
    ("Comparison table again, with everything", f'!python -m research.compare --results {R} --out "$DIR/comparison.md"'),
]


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(True)}


def code(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": text.strip("\n").splitlines(True)}


cells = [
    md("""
# Raven challenge: all model runs on the full development data

1. **Runtime → Change runtime type → T4 GPU.**
2. In My Drive/raven, put the two files the laptop just built: `features_dev.parquet` and
   `features_fine_dev.parquet` (replace the old ones).
3. **Runtime → Run all.** The first part (down to "ESSENTIAL DONE") is everything the holdout
   needs. The rest is extra; stop it if time runs out.
4. Download the `results` folder (zip it in Drive), `comparison.md` and `importance.md` from
   My Drive/raven and send them in the chat.
"""),
    code("""
from google.colab import drive
drive.mount('/content/drive')
DIR = '/content/drive/MyDrive/raven'
import os, time, pandas as pd
for f in ['features_dev.parquet', 'features_fine_dev.parquet']:
    assert os.path.exists(f'{DIR}/{f}'), f'put {f} in My Drive/raven first'
d = pd.read_parquet(f'{DIR}/features_dev.parquet', columns=['t'])
end = pd.Timestamp(d.t.max(), unit='s')
print('development data:', pd.Timestamp(d.t.min(), unit='s'), 'to', end, 'UTC,', len(d), 'rows')
assert end >= pd.Timestamp('2026-12-05 18:00'), 'features_dev.parquet is the OLD 24 h file: upload the one built today'
!pip -q install duckdb
import torch
assert torch.cuda.is_available(), 'No GPU: Runtime > Change runtime type > T4 GPU, then Run all again'
print('GPU:', torch.cuda.get_device_name(0))
# keep the preview results apart, so nothing from the 24 h runs gets mixed in
res = f'{DIR}/results'
if os.path.isdir(res) and not os.path.exists(f'{res}/FULL_DATA'):
    os.rename(res, f'{DIR}/results_preview_{time.strftime("%Y%m%d_%H%M%S")}')
os.makedirs(res, exist_ok=True)
open(f'{res}/FULL_DATA', 'w').write('results on the full development data\\n')
"""),
    code("!mkdir -p research"),
]
for m in MODULES:
    cells.append(code(f"%%writefile research/{m}\n" + (ROOT / "research" / m).read_text(encoding="utf-8")))
for title, cmd in ESSENTIAL:
    cells += [md(f"### {title}"), code(cmd)]
cells.append(md("## ===== ESSENTIAL DONE =====\nEverything below is extra. Download the results now if time is short."))
for title, cmd in EXTRA:
    cells += [md(f"### {title}"), code(cmd)]
cells.append(code('!ls -la "$DIR/results"'))

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
                                    "kernelspec": {"name": "python3", "display_name": "Python 3"}},
      "nbformat": 4, "nbformat_minor": 5}
out = ROOT / "notebooks" / "colab_all.ipynb"
out.write_text(json.dumps(nb, indent=1), encoding="utf-8")
print(f"wrote {out}")
