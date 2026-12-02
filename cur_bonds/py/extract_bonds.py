#!/usr/bin/env python3
"""Extract current Fixed Income positions from the latest Schwab positions CSV."""

import argparse
import csv
import sys
from pathlib import Path

DOWNLOAD_DIR = Path.home() / "Downloads"
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "output"
OUTPUT_FILE = OUTPUT_DIR / "bond_listing.csv"
FILE_PATTERN = "All-Accounts-Positions-*.csv"


def latest_download(download_dir: Path) -> Path:
    files = list(download_dir.glob(FILE_PATTERN))
    if not files:
        raise FileNotFoundError(
            f"No files matching {FILE_PATTERN!r} found in {download_dir}"
        )
    # Download modification time determines the newest file; filename breaks ties.
    return max(files, key=lambda path: (path.stat().st_mtime, path.name))


def extract_positions(input_file: Path, output_file: Path) -> int:
    account = ""
    headers = None
    asset_type_index = None
    account_index = None
    extracted = 0
    wrote_header = False

    output_file.parent.mkdir(parents=True, exist_ok=True)
    temp_file = output_file.with_suffix(output_file.suffix + ".tmp")

    try:
        with input_file.open("r", newline="", encoding="utf-8-sig") as source:
            reader = csv.reader(source)
            with temp_file.open("w", newline="", encoding="utf-8") as destination:
                writer = csv.writer(destination)

                for row in reader:
                    if not row or not any(cell.strip() for cell in row):
                        continue

                    # Schwab places each account name on its own row.
                    if len(row) == 1:
                        label = row[0].strip()
                        if label and not label.lower().startswith("positions for "):
                            account = label
                        continue

                    # Each account starts a new copy of the column header.
                    if row[0].strip().lower() == "symbol":
                        headers = [name.strip() for name in row if name.strip()]
                        try:
                            asset_type_index = next(
                                i for i, name in enumerate(row)
                                if name.strip().lower() == "asset type"
                            )
                        except StopIteration:
                            raise ValueError(
                                f"Could not find 'Asset Type' column in {input_file}"
                            )
                        if not wrote_header:
                            writer.writerow(["Account"] + headers)
                            wrote_header = True
                        continue

                    if headers is None or not account:
                        continue

                    # Ignore totals, footers, and malformed/short rows.
                    if len(row) <= asset_type_index:
                        continue
                    if row[0].strip().lower() in {
                        "positions total", "account total", "cash & cash investments"
                    }:
                        continue

                    if row[asset_type_index].strip().casefold() != "fixed income":
                        continue

                    # Keep all named Schwab columns; discard Schwab's trailing blank column.
                    position = row[:len(headers)]
                    if len(position) < len(headers):
                        position.extend([""] * (len(headers) - len(position)))
                    writer.writerow([account] + position)
                    extracted += 1

        if headers is None:
            raise ValueError(f"No Schwab column header was found in {input_file}")

        temp_file.replace(output_file)
    except Exception:
        temp_file.unlink(missing_ok=True)
        raise

    return extracted


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create a CSV containing only Schwab Fixed Income positions."
    )
    parser.add_argument(
        "--input", type=Path,
        help="Optional specific Schwab CSV. By default, use the newest download."
    )
    args = parser.parse_args()

    try:
        input_file = args.input.expanduser().resolve() if args.input else latest_download(DOWNLOAD_DIR)
        if not input_file.is_file():
            raise FileNotFoundError(f"Input file does not exist: {input_file}")

        count = extract_positions(input_file, OUTPUT_FILE)
        print("=" * 64)
        print(" Schwab Fixed Income Position Extractor")
        print("=" * 64)
        print(f"Input file : {input_file}")
        print(f"Output file: {OUTPUT_FILE}")
        print(f"Positions  : {count}")
        print("=" * 64)
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
