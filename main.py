from dataclasses import dataclass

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
PAUSE = 1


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


def run_countries(selected_keys: list[str] | set[str] | None = None) -> None:
    if selected_keys is None:
        jobs = COUNTRIES
    elif isinstance(selected_keys, list):
        by_key = {job.key: job for job in COUNTRIES}
        jobs = [by_key[k] for k in selected_keys if k in by_key]
    else:
        jobs = [job for job in COUNTRIES if job.key in selected_keys]

    for job in jobs:
        print(f"\n--- Processing {job.label} ---")
        scraper = job.scraper_cls(BASE_DIR, DEBUG)
        scraper.execute(
            headless=job.headless,
            overwrite_charts=OVERWRITE_CHARTS,
            pause=PAUSE,
        )


if __name__ == "__main__":
    print("=== STARTING AIP CHARTS DOWNLOAD ===")

    # Run a subset without commenting/uncommenting functions
    # run_countries(["spain", "italy", "france"])
    run_countries(["germany"])
    # Or run everything:
    # run_countries()

    print("\n=== ALL PROCESSES COMPLETED! ===")