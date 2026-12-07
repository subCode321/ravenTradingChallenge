"""Write notebooks/kaggle_part2.ipynb: the slower model runs on a Kaggle GPU, in parallel with Colab.

    python scripts/make_kaggle_notebook.py

Colab runs ridge, (e)/(f) and the (c)/(d) networks; this notebook runs (e)/(f) (needed for B),
the tanh networks, the Transformer and B. Results go to /kaggle/working/results (Output tab).
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = ["__init__.py", "data.py", "split.py", "metrics.py", "features.py", "ridge.py", "nn.py", "deep.py",
           "reference.py", "regime.py", "combine.py", "compare.py"]
F, R = '--features "$DIR"', '"$OUT"'
STEPS = [
    ("(e)/(f) reference models (needed for B)", f"!python -m research.reference {F} --out {R}"),
    ("tanh network", f"!python -m research.deep --family mlp_tanh {F} --out {R}"),
    ("tanh network + regime inputs", f"!python -m research.deep --family mlp_tanh_regime {F} --out {R}"),
    ("Transformer", f"!python -m research.deep --family transformer {F} --out {R}"),
    ("B: the average", f"!python -m research.combine {F} --results {R}"),
]


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(True)}


def code(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": text.strip("\n").splitlines(True)}


cells = [
    md("""
# Raven challenge, part 2 on Kaggle: tanh networks, Transformer and B

1. **Add Input → Upload** a dataset containing `features_dev.parquet` (any dataset name).
2. **Settings → Accelerator → GPU T4 x2** (or P100). **Settings → Internet → On.**
3. **Run All.** Each step saves to `/kaggle/working/results` as it finishes.
4. Download the files from the **Output** panel on the right (or `results.zip`, made at the end).
"""),
    code("""
import glob, os, subprocess, sys
hits = glob.glob('/kaggle/input/**/features_dev.parquet', recursive=True)
assert hits, 'Add Input: upload a dataset with features_dev.parquet first'
DIR = os.path.dirname(hits[0])
OUT = '/kaggle/working/results'
os.makedirs(OUT, exist_ok=True)
import pandas as pd
d = pd.read_parquet(hits[0], columns=['t'])
end = pd.Timestamp(d.t.max(), unit='s')
print('features:', hits[0], '|', pd.Timestamp(d.t.min(), unit='s'), 'to', end, 'UTC,', len(d), 'rows')
assert end >= pd.Timestamp('2026-12-05 18:00'), 'this is the OLD 24 h file: upload the one built today'
try:
    import duckdb
except ImportError:
    subprocess.run([sys.executable, '-m', 'pip', '-q', 'install', 'duckdb'], check=True)
import torch
assert torch.cuda.is_available(), 'No GPU: Settings > Accelerator > GPU, then Run All again'
print('GPU:', torch.cuda.get_device_name(0))
"""),
]
# Plain Python instead of %%writefile, which Kaggle's editor can mangle.
SRC = {m: (ROOT / "research" / m).read_text(encoding="utf-8") for m in MODULES}
cells.append(code("import os, json\nos.makedirs('research', exist_ok=True)\nSRC = json.loads(" + repr(json.dumps(SRC)) + ")\n"
                  "for name, text in SRC.items():\n    open(f'research/{name}', 'w', encoding='utf-8').write(text)\n"
                  "print('wrote', len(SRC), 'modules')"))
for title, cmd in STEPS:
    cells += [md(f"### {title}"), code(cmd)]
cells.append(code('!cd /kaggle/working && zip -qr results.zip results && ls -la results'))

nb = {"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"}},
      "nbformat": 4, "nbformat_minor": 5}
out = ROOT / "notebooks" / "kaggle_part2.ipynb"
out.write_text(json.dumps(nb, indent=1), encoding="utf-8")
print(f"wrote {out}")
