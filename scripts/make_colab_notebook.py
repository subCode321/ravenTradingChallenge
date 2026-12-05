"""Write notebooks/colab_deep.ipynb: a self-contained Colab notebook for the RNN and Transformer
families of research.deep. It embeds the research modules it needs (written to disk with
%%writefile), so the private repo doesn't have to be cloned inside Colab.

    python scripts/make_colab_notebook.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = ["__init__.py", "data.py", "split.py", "metrics.py", "features.py", "ridge.py", "deep.py",
           "regime.py", "multihorizon.py", "features_fine.py", "fine.py", "combine.py", "reference.py"]


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(True)}


def code(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": text.strip("\n").splitlines(True)}


cells = [
    md("""
# Raven challenge: sequence-model families on a GPU

Runs `research.deep` (DECISIONS.md, entries 3 and 4) for the families listed in the run
cells below, 20 settings each, both horizons, on the development features only.

1. **Runtime → Change runtime type → T4 GPU** (or any GPU).
2. Put `features_dev.parquet` in a Google Drive folder called `raven` (My Drive/raven).
3. **Runtime → Run all.** Results are saved to My Drive/raven/results as each family and
   horizon finishes, so a disconnect loses at most the one in progress.
4. Download the `deep_*.json` files from that folder and upload them to the chat.
"""),
    code("""
from google.colab import drive
drive.mount('/content/drive')
DIR = '/content/drive/MyDrive/raven'
import os
assert os.path.exists(f'{DIR}/features_dev.parquet'), 'put features_dev.parquet in My Drive/raven first'
!pip -q install duckdb
import torch
assert torch.cuda.is_available(), 'No GPU: Runtime > Change runtime type > T4 GPU, then Run all again'
print('GPU:', torch.cuda.get_device_name(0))
"""),
    code("!mkdir -p research"),
]
for m in MODULES:
    cells.append(code(f"%%writefile research/{m}\n" + (ROOT / "research" / m).read_text(encoding="utf-8")))
import sys
FAMILIES = sys.argv[1:] or ["rnn", "transformer"]
for fam in FAMILIES:
    if fam == "fine":                               # DECISIONS 9: model C, both horizons
        cells.append(code("!python -m research.fine --features \"$DIR\" --out \"$DIR/results\""))
        continue
    if fam == "transformer_mh":                     # DECISIONS 7: its own module, 5 s only
        cells.append(code("!python -m research.multihorizon --features \"$DIR\" --out \"$DIR/results\""))
        continue
    for h in (5, 30):
        cells.append(code(f"!python -m research.deep --family {fam} --horizons {h} "
                          f"--features \"$DIR\" --out \"$DIR/results\""))
cells.append(code("!ls -la \"$DIR/results\""))
if "fine" in FAMILIES:
    cells.insert(2, code("""
import os
assert os.path.exists(f'{DIR}/features_fine_dev.parquet'), ('put features_fine_dev.parquet (from the laptop: '
    'python -m research.features_fine --end 1796322269) in My Drive/raven')
print('sub-second file OK')
"""))
if any(f.endswith("_raw") or f == "transformer_mh" for f in FAMILIES):
    cells.insert(2, code("""
import pandas as pd
cols = pd.read_parquet(f'{DIR}/features_dev.parquet').columns
assert 'spot_move_1' in cols, ('features_dev.parquet in My Drive/raven is the OLD file: rebuild it on the laptop '
                               '(git pull; python -m research.features --end 1796322269) and replace it in Drive')
print('features file OK')
"""))

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
                                    "kernelspec": {"name": "python3", "display_name": "Python 3"}},
      "nbformat": 4, "nbformat_minor": 5}
out = ROOT / "notebooks" / ("colab_deep.ipynb" if FAMILIES == ["rnn", "transformer"] else f"colab_{'_'.join(FAMILIES)}.ipynb")
out.write_text(json.dumps(nb, indent=1), encoding="utf-8")
print(f"wrote {out}")
