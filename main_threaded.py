from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from threading import Lock
import time
import threading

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
OVERWRITE_CHARTS = True
DEBUG = True
PAUSE = 0
MAX_WORKERS = 10

print_lock = Lock()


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


def _run_job(
    job: CountryJob,
    overwrite_charts: bool,
    worker_id: int,
) -> tuple[str, bool, str, float]:
    # Instantiate per thread so each worker keeps its own scraper state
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
        return (job.key, True, "OK", time.perf_counter() - t0)
    except Exception as exc:
        return (job.key, False, str(exc), time.perf_counter() - t0)


def run_countries_threaded(
    selected_keys: list[str] | set[str] | None = None,
    max_workers: int = MAX_WORKERS,
    overwrite_charts: bool | None = None,
) -> None:
    t0 = time.perf_counter()
    effective_overwrite = OVERWRITE_CHARTS if overwrite_charts is None else overwrite_charts

    if selected_keys is None:
        jobs = COUNTRIES
    elif isinstance(selected_keys, list):
        by_key = {job.key: job for job in COUNTRIES}
        jobs = [by_key[k] for k in selected_keys if k in by_key]
    else:
        jobs = [job for job in COUNTRIES if job.key in selected_keys]

    results: list[tuple[str, bool, str, float]] = []

    if jobs:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {
                pool.submit(_run_job, job, effective_overwrite, idx): job.key
                for idx, job in enumerate(jobs, start=1)
            }
            for fut in as_completed(futures):
                results.append(fut.result())

    elapsed_total = time.perf_counter() - t0

    print("\n=== SUMMARY ===")
    for key, ok, info, elapsed in results:
        status = "OK" if ok else "ERROR"
        print(f"  {key:<12} {status:<5} {elapsed:6.1f}s  {info}")

    failed = [key for key, ok, _, _ in results if not ok]
    if failed:
        print(f"\n[WARN] Total: {elapsed_total:.1f}s | Errors in: {', '.join(failed)}")
    else:
        print(f"\n[INFO] Total: {elapsed_total:.1f}s | All OK")


def download_and_heal() -> None:
    # Run a full overwrite pass first, then retry passes to catch transient failures
    run_countries_threaded(overwrite_charts=True)
    run_countries_threaded(overwrite_charts=False)
    # run_countries_threaded(overwrite_charts=False)


if __name__ == "__main__":
    t0 = time.perf_counter()
    print("=== STARTING AIP CHARTS DOWNLOAD ===")

    # Pass a list to preserve explicit order, a set for unordered subset, or None for all
    # run_countries_threaded(["germany"])
    # run_countries_threaded(["italy", "spain", "france"])

    # Or run everything:
    run_countries_threaded()

    #Or run the safe combo:
    # download_and_heal()

    print(f"\n=== ALL PROCESSES COMPLETED! ({time.perf_counter() - t0:.1f}s) ===")