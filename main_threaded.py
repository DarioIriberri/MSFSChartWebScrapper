from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from threading import Lock
import time
import threading
from datetime import datetime
import shutil
from pathlib import Path

from scrapper_spain import SpainScraper
from scrapper_france import FranceScraper
from scrapper_italy import ItalyScraper
from scrapper_germany import GermanyScraper
from scrapper_portugal import PortugalScraper
from scrapper_netherlands import NetherlandsScraper
from scrapper_austria import AustriaScraper
from scrapper_switzerland import SwitzerlandScraper
from scrapper_uk import UKScraper
from scrapper_ireland import IrelandScraper

BASE_DIR = r"Z:\MSFS2020\Airports\Airport Charts"
OVERWRITE_CHARTS = False
DEBUG = False
# BACKUP_AND_CLEAN_CHARTS = True
BACKUP_AND_CLEAN_CHARTS = False
PAUSE = 0
MAX_WORKERS = 10

print_lock = Lock()
_backup_done = False


@dataclass(frozen=True)
class CountryJob:
    key: str
    label: str
    scraper_cls: type
    headless: bool = True


COUNTRIES = [
    CountryJob("spain", "Spain", SpainScraper),
    CountryJob("france", "France", FranceScraper),
    CountryJob("italy", "Italy", ItalyScraper),
    CountryJob("germany", "Germany", GermanyScraper),
    CountryJob("portugal", "Portugal", PortugalScraper),
    CountryJob("netherlands", "Netherlands", NetherlandsScraper, headless=False),
    CountryJob("austria", "Austria", AustriaScraper),
    CountryJob("switzerland", "Switzerland", SwitzerlandScraper),
    CountryJob("uk", "United Kingdom", UKScraper),
    CountryJob("ireland", "Ireland", IrelandScraper),
]


def _resolve_jobs(selected_keys: list[str] | set[str] | None = None) -> list[CountryJob]:
    if selected_keys is None:
        return list(COUNTRIES)
    if isinstance(selected_keys, list):
        by_key = {job.key: job for job in COUNTRIES}
        return [by_key[k] for k in selected_keys if k in by_key]
    return [job for job in COUNTRIES if job.key in selected_keys]


def _get_job_prefixes(jobs: list[CountryJob]) -> tuple[str, ...]:
    prefixes: list[str] = []
    for job in jobs:
        scraper = job.scraper_cls(BASE_DIR, DEBUG)
        raw = scraper.get_icao_prefixes()
        if isinstance(raw, (tuple, list, set)):
            prefixes.extend(str(p).upper() for p in raw if p)
        elif raw:
            prefixes.append(str(raw).upper())
    return tuple(dict.fromkeys(prefixes))


def backup_and_clean_pdfs(
    base_dir: str | Path,
    jobs: list[CountryJob],
    debug: bool = DEBUG,
) -> Path | None:

    global _backup_done
    if _backup_done:
        return None

    if debug:
        print("[BACKUP] DEBUG=True -> skipping backup and PDF cleanup.")
        return None

    src = Path(base_dir)
    if not src.exists():
        print(f"[BACKUP] Source directory does not exist, skipping: {src}")
        return None

    stamp = datetime.now().strftime("%d-%m-%Y %H-%M-%S")
    dst = src.parent / f"{src.name} {stamp}"

    print(f"[BACKUP] Copying '{src}' -> '{dst}'...")
    shutil.copytree(src, dst, dirs_exist_ok=True)

    prefixes = _get_job_prefixes(jobs)
    removed = 0

    for folder in src.iterdir():
        if not folder.is_dir() or len(folder.name) < 4:
            continue
        icao = folder.name[:4].upper()
        if prefixes and not icao.startswith(prefixes):
            continue
        for pdf in folder.rglob("*.pdf"):
            if pdf.is_file():
                pdf.unlink()
                removed += 1

    _backup_done = True
    print(f"[BACKUP] Done. Removed {removed} PDF(s) for {[j.key for j in jobs]} in '{src}'.")
    return dst


def _run_job(
    job: CountryJob,
    overwrite_charts: bool,
    worker_id: int,
) -> tuple[str, bool, str, float, dict]:
    t0 = time.perf_counter()
    scraper = job.scraper_cls(BASE_DIR, DEBUG, worker_id=worker_id)
    tid = threading.get_ident()
    try:
        with print_lock:
            print(f"\n--- [W-{worker_id}/T-{tid}] [{job.key}] Starting {job.label} ---")
        scraper.execute(
            headless=job.headless,
            overwrite_charts=overwrite_charts,
            pause=PAUSE,
        )
        stats = getattr(scraper, "last_stats", {}) or {}
        total = stats.get("airports_total", 0)
        failed_ap = stats.get("airports_failed", 0)
        ok_ap = stats.get("airports_ok", total - failed_ap)
        failed_icaos = list(stats.get("failed_airports") or [])

        if total == 0:
            return (job.key, False, "0 airports matched", time.perf_counter() - t0, stats)
        if failed_ap > 0:
            suffix = f": {', '.join(failed_icaos)}" if failed_icaos else ""
            return (job.key, False, f"{ok_ap}/{total} airports OK ({failed_ap} failed{suffix})", time.perf_counter() - t0, stats)
        return (job.key, True, f"OK ({ok_ap}/{total})", time.perf_counter() - t0, stats)
    except Exception as exc:
        return (job.key, False, str(exc), time.perf_counter() - t0, {})


def run_countries_threaded(
    selected_keys: list[str] | set[str] | None = None,
    overwrite_charts: bool | None = None,
    backup_and_clean_charts: bool | None = None,
) -> None:

    t0 = time.perf_counter()
    effective_overwrite = OVERWRITE_CHARTS if overwrite_charts is None else overwrite_charts
    effective_backup_and_clean = BACKUP_AND_CLEAN_CHARTS if backup_and_clean_charts is None else backup_and_clean_charts
    jobs = _resolve_jobs(selected_keys)

    if effective_backup_and_clean and jobs:
        backup_and_clean_pdfs(BASE_DIR, jobs, debug=DEBUG)

    results: list[tuple[str, bool, str, float, dict]] = []
    num_workers = max(1, min(MAX_WORKERS, len(jobs)))
    if jobs:
        with ThreadPoolExecutor(max_workers=num_workers) as pool:
            futures = {
                pool.submit(_run_job, job, effective_overwrite, idx): job.key
                for idx, job in enumerate(jobs, start=1)
            }
            for fut in as_completed(futures):
                results.append(fut.result())

    elapsed_total = time.perf_counter() - t0

    print("\n=== SUMMARY ===")
    for key, ok, info, elapsed, _ in results:
        status = "OK" if ok else "ERROR"
        print(f"  {key:<12} {status:<5} {elapsed:6.1f}s  {info}")

    failed = [
        f"{k} [{', '.join(s.get('failed_airports') or [])}]" if s.get("failed_airports") else k
        for k, ok, _, _, s in results if not ok
    ]
    if failed:
        print(f"\n[WARN] Total: {elapsed_total:.1f}s")
    else:
        print(f"\n[INFO] Total: {elapsed_total:.1f}s | All OK")


def download_and_heal() -> None:
    # Run a full overwrite pass first, then retry passes to catch transient failures
    run_countries_threaded(overwrite_charts=True, backup_and_clean_charts=True)
    run_countries_threaded(overwrite_charts=False, backup_and_clean_charts=False)
    # run_countries_threaded(overwrite_charts=False)


if __name__ == "__main__":
    t0 = time.perf_counter()
    print("=== STARTING AIP CHARTS DOWNLOAD ===")

    # Pass a list to preserve explicit order, a set for unordered subset, or None for all
    # run_countries_threaded(["netherlands"])
    # run_countries_threaded(["italy", "france"])

    # Or run everything:
    run_countries_threaded()

    # Or run the safe combo:
    # download_and_heal()

    print(f"\n=== ALL PROCESSES COMPLETED! ({time.perf_counter() - t0:.1f}s) ===")