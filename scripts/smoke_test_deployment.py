"""Verify the deployed API and frontend routes after a Vercel release."""

from __future__ import annotations

import argparse
import json
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def fetch(url: str) -> tuple[int, bytes]:
    try:
        with urlopen(url, timeout=15) as response:
            return response.status, response.read()
    except HTTPError as exc:
        return exc.code, exc.read()
    except URLError as exc:
        raise RuntimeError(f"Tidak dapat menghubungi {url}: {exc.reason}") from exc


def run_smoke_tests(api_url: str, frontend_url: str) -> None:
    api_base = api_url.rstrip("/")
    frontend_base = frontend_url.rstrip("/")

    status, body = fetch(f"{api_base}/api/health")
    if status != 200:
        raise RuntimeError(f"/api/health mengembalikan HTTP {status}.")
    health = json.loads(body)
    if health != {"status": "ok", "data_loaded": True}:
        raise RuntimeError(f"Health check tidak valid: {health!r}")

    status, body = fetch(f"{api_base}/api/metadata")
    if status != 200:
        raise RuntimeError(f"/api/metadata mengembalikan HTTP {status}.")
    metadata = json.loads(body)
    if not metadata.get("source_name") or not metadata.get("categories"):
        raise RuntimeError("Metadata API tidak mengembalikan dataset yang siap digunakan.")

    status, body = fetch(frontend_base)
    if status != 200 or b"Studi Kasus E-Commerce Indonesia" not in body:
        raise RuntimeError(f"Halaman frontend tidak valid (HTTP {status}).")

    status, _ = fetch(f"{frontend_base}/__smoke_test_route_not_found__")
    if status != 404:
        raise RuntimeError(f"Route frontend yang tidak dikenal seharusnya 404, menerima {status}.")

    print("Deployment smoke tests passed: health, metadata, frontend, and 404.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", required=True, help="Base URL for the FastAPI project.")
    parser.add_argument("--frontend-url", required=True, help="Base URL for the frontend project.")
    args = parser.parse_args()
    run_smoke_tests(args.api_url, args.frontend_url)


if __name__ == "__main__":
    main()
