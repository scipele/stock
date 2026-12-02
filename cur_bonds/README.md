from pathlib import Path
import pypandoc

readme = """# Schwab Fixed Income Extractor

Extracts current **Fixed Income** positions from the latest Schwab
`All-Accounts-Positions-*.csv` download and writes them to
`output/bond_listing.csv`.

## Project structure

```text
cur_bonds/
├── output/
│   └── bond_listing.csv
├── py/
│   └── extract_bonds.py
├── script/
│   └── run_bonds.sh
└── README.md
```

## Run

```bash
/home/dev/stock/cur_bonds/script/run_bonds.sh
```

The runner uses `/home/dev/py/.venv/bin/python`. The script searches
`~/Downloads` and selects the newest matching Schwab export by file
modification time.

## Output

- File: `/home/dev/stock/cur_bonds/output/bond_listing.csv`
- Includes only rows where `Asset Type` is `Fixed Income`.
- Adds `Account` as the first column and retains Schwab's original columns.
- Repeated account headers and summary rows are not written as positions.

## Process a specific download

An optional input path bypasses the automatic latest-file selection:

```bash
/home/dev/stock/cur_bonds/script/run_bonds.sh \\
  --input /home/ts/Downloads/All-Accounts-Positions-2026-12-02-145117.csv
```
"""

out = Path("/mnt/data/cur_bonds/README.md")
out.parent.mkdir(parents=True, exist_ok=True)
pypandoc.convert_text(readme, "md", format="md", outputfile=str(out), extra_args=["--standalone"])
print(f"Created: {out}")
print(f"Size: {out.stat().st_size} bytes")
