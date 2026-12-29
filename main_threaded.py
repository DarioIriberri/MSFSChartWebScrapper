from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from threading import Lock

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
PAUSE = 1
MAX_WORKERS = 6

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


def _run_job(job: CountryJob) -> tuple[str, bool, str]:
    # Instantiate per thread so each worker keeps its own scraper state
    scraper = job.scraper_cls(BASE_DIR, DEBUG)
    try:
        with print_lock:
            print(f"\n--- [{job.key}] Starting {job.label} ---")
        scraper.execute(
            headless=job.headless,
            overwrite_charts=OVERWRITE_CHARTS,
            pause=PAUSE,
        )
        return (job.key, True, "OK")
    except Exception as exc:
        return (job.key, False, str(exc))


def run_countries_threaded(
    selected_keys: list[str] | set[str] | None = None,
    max_workers: int = MAX_WORKERS,
) -> None:
    if selected_keys is None:
        jobs = COUNTRIES
    elif isinstance(selected_keys, list):
        by_key = {job.key: job for job in COUNTRIES}
        jobs = [by_key[k] for k in selected_keys if k in by_key]
    else:
        jobs = [job for job in COUNTRIES if job.key in selected_keys]

    # Run interactive/2FA scrapers sequentially to avoid window focus and prompt clashes
    interactive = [j for j in jobs if not j.headless]
    batch = [j for j in jobs if j.headless]

    results: list[tuple[str, bool, str]] = []

    for job in interactive:
        result = _run_job(job)
        results.append(result)
        with print_lock:
            key, ok, info = result
            print(f"[{key}] {'OK' if ok else 'ERROR'}: {info}")

    if batch:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(_run_job, job): job.key for job in batch}
            for fut in as_completed(futures):
                result = fut.result()
                results.append(result)
                with print_lock:
                    key, ok, info = result
                    print(f"[{key}] {'OK' if ok else 'ERROR'}: {info}")

    failed = [key for key, ok, _ in results if not ok]
    if failed:
        print(f"\n[WARN] Finished with errors in: {', '.join(failed)}")


if __name__ == "__main__":
    print("=== STARTING AIP CHARTS DOWNLOAD ===")

    # Pass a list to preserve explicit order, a set for unordered subset, or None for all
    run_countries_threaded(["italy", "spain", "france"])
    # run_countries_threaded(["germany"])
    # Or run everything:
    # run_countries_threaded()

    print("\n=== ALL PROCESSES COMPLETED! ===")