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

def download_spain():
    print("\n--- Processing Spain ---")
    SpainScraper(BASE_DIR, DEBUG).execute(headless=True, overwrite_charts=OVERWRITE_CHARTS)

def download_france():
    print("\n--- Processing France ---")
    FranceScraper(BASE_DIR, DEBUG).execute(headless=True, overwrite_charts=OVERWRITE_CHARTS)

def download_italy():
    print("\n--- Processing Italy ---")
    ItalyScraper(BASE_DIR, DEBUG).execute(headless=True, overwrite_charts=OVERWRITE_CHARTS)

def download_germany():
    print("\n--- Processing Germany ---")
    GermanyScraper(BASE_DIR, DEBUG).execute(headless=True, overwrite_charts=OVERWRITE_CHARTS)

def download_portugal():
    print("\n--- Processing Portugal ---")
    PortugalScraper(BASE_DIR, DEBUG).execute(headless=True, overwrite_charts=OVERWRITE_CHARTS)

def download_netherlands():
    print("\n--- Processing Netherlands ---")
    NetherlandsScraper(BASE_DIR, DEBUG).execute(headless=False, overwrite_charts=OVERWRITE_CHARTS)

def download_austria():
    print("\n--- Processing Austria ---")
    AustriaScraper(BASE_DIR, DEBUG).execute(headless=True, overwrite_charts=OVERWRITE_CHARTS)

def download_switzerland():
    print("\n--- Processing Switzerland ---")
    SwitzerlandScraper(BASE_DIR, DEBUG).execute(headless=True, overwrite_charts=OVERWRITE_CHARTS)

def download_uk():
    print("\n--- Processing United Kingdom ---")
    UKScraper(BASE_DIR, DEBUG).execute(headless=True, overwrite_charts=OVERWRITE_CHARTS)

def download_ireland():
    print("\n--- Processing Ireland ---")
    IrelandScraper(BASE_DIR, DEBUG).execute(headless=True, overwrite_charts=OVERWRITE_CHARTS)

if __name__ == "__main__":
    print("=== STARTING AIP CHARTS DOWNLOAD ===")

    # Comment or uncomment based on what you want to execute
    # download_spain()
    download_france()
    # download_italy()
    # download_germany()
    # download_portugal()
    # download_netherlands()
    # download_austria()
    # download_switzerland()
    # download_uk()
    # download_ireland()

    print("\n=== ALL PROCESSES COMPLETED! ===")