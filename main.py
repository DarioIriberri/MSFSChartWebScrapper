from dataclasses import dataclass
import time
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
DEBUG = True
BACKUP_AND_CLEAN_CHARTS = False
PAUSE = 0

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

    stamp = datetime.now().strftime("%d-%m-%Y")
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


def run_countries(selected_keys: list[str] | set[str] | None = None) -> None:
    t0 = time.perf_counter()
    jobs = _resolve_jobs(selected_keys)

    if BACKUP_AND_CLEAN_CHARTS and jobs:
        backup_and_clean_pdfs(BASE_DIR, jobs, debug=DEBUG)

    results: list[tuple[str, bool, str, float]] = []

    for job in jobs:
        print(f"\n--- Processing {job.label} ---")
        job_t0 = time.perf_counter()
        scraper = job.scraper_cls(BASE_DIR, DEBUG)
        try:
            scraper.execute(
                headless=job.headless,
                overwrite_charts=OVERWRITE_CHARTS,
                pause=PAUSE,
            )
            results.append((job.key, True, "OK", time.perf_counter() - job_t0))
        except Exception as exc:
            results.append((job.key, False, str(exc), time.perf_counter() - job_t0))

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


if __name__ == "__main__":
    t0 = time.perf_counter()
    print("=== STARTING AIP CHARTS DOWNLOAD ===")

    # Run a subset without commenting/uncommenting functions
    # run_countries(["spain", "italy", "france"])
    run_countries(["spain"])
    # Or run everything:
    # run_countries()

    print(f"\n=== ALL PROCESSES COMPLETED! ({time.perf_counter() - t0:.1f}s) ===")