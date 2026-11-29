"""Build the compressed, cleaned dataset bundled with the API."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from src.cleaning import clean_sales_data
from src.data_loader import load_workbook

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT_DIR / "data" / "Indonesia_ECommerce_Study_Case.xlsx"
DEFAULT_CACHE = ROOT_DIR / "data" / "cleaned_sales.csv.gz"
DEFAULT_QUALITY = ROOT_DIR / "data" / "cleaned_sales_quality.json"


def build_clean_cache(
    source_path: str | Path = DEFAULT_SOURCE,
    cache_path: str | Path = DEFAULT_CACHE,
    quality_path: str | Path = DEFAULT_QUALITY,
) -> None:
    clean, quality = clean_sales_data(load_workbook(source_path))
    cache_file = Path(cache_path)
    report_file = Path(quality_path)
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    report_file.parent.mkdir(parents=True, exist_ok=True)
    clean.to_csv(
        cache_file,
        index=False,
        compression={"method": "gzip", "compresslevel": 9, "mtime": 0},
    )
    report_file.write_text(
        json.dumps(asdict(quality), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--quality", type=Path, default=DEFAULT_QUALITY)
    args = parser.parse_args()
    build_clean_cache(args.source, args.cache, args.quality)


if __name__ == "__main__":
    main()
