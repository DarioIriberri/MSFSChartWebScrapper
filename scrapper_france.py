from urllib.parse import urljoin
import time
from pathlib import Path
from base_web_scrapper import BaseAIPScraper
import re
from urllib.parse import urljoin

# URL = "https://www.sia.aviation-civile.gouv.fr/media/dvd/eAIP_29_OCT_2026/FRANCE/AIRAC-2026-10-29/html/eAIP/"
# URL = "https://www.sia.aviation-civile.gouv.fr/media/dvd/eAIP_24_DEC_2026/FRANCE/AIRAC-2026-12-24/html/eAIP/"
URL = "https://www.sia.aviation-civile.gouv.fr/"

class FranceScraper(BaseAIPScraper):
    def get_icao_prefixes(self) -> tuple:
        return ("LF", "SO", "TF", "FM", "NW", "NT")

    def get_current_url(self, page) -> str:
        page.goto(URL, wait_until="domcontentloaded", timeout=30000)

        # Abrir el menú AIP si hace falta (en tu captura ya está visible)
        aip_menu = page.locator("a", has_text="AIP").first
        if aip_menu.count():
            aip_menu.hover()

        link = page.locator("#menusite a", has_text="eAIP FRANCE").first
        link.wait_for(state="attached", timeout=15000)
        href = link.get_attribute("href")
        if not href:
            raise RuntimeError("eAIP FRANCE sin href")

        # A partir de aquí, solo el paso 2
        page.goto(urljoin(page.url, href), wait_until="domcontentloaded", timeout=30000)
        candidates = page.locator("object[data], iframe[src]").all()
        media_home = None

        for el in candidates:
            url = el.get_attribute("data") or el.get_attribute("src") or ""
            if "/media/dvd/eAIP_" in url and "FRANCE" in url:
                media_home = url
                break

        if not media_home:
            raise RuntimeError("No se encontró el <object>/<iframe> del eAIP FRANCE")

        base_dir = urljoin(page.url, media_home).rsplit("/", 1)[0] + "/"
        m = re.search(r"eAIP_(\d{2})_([A-Z]{3})_(\d{4})", media_home)
        if not m:
            return urljoin(base_dir, "html/eAIP/")

        months = {
            "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04",
            "MAY": "05", "JUN": "06", "JUL": "07", "AUG": "08",
            "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
        }
        day, mon, year = m.groups()

        final_url = urljoin(base_dir, f"AIRAC-{year}-{months[mon]}-{day}/html/eAIP/")
        return final_url

    def setup_session(self, page):
        pass

    def process_airport(self, page, icao: str):
        current_url = self.get_current_url(page)
        # Build the aerodrome page URL using urljoin
        aerodrome_url = urljoin(current_url, f"FR-AD-2.{icao}-fr-FR.html")
        page.goto(aerodrome_url, wait_until="networkidle", timeout=30000)
        # time.sleep(2)

        pdf_locators = page.locator("a[href*='.pdf']").all()
        charts = []

        for locator in pdf_locators:
            href = locator.get_attribute("href")
            if not href:
                continue

            # urljoin cleanly resolves absolute, relative, and leading-slash URLs
            full_url = urljoin(current_url, href)

            try:
                link_text = locator.inner_text().strip()
                if not link_text:
                    row = locator.locator("xpath=ancestor::tr")
                    link_text = row.inner_text().strip()
            except Exception:
                link_text = ""

            prefix_to_remove = f"AD_2_{icao}_"
            if link_text.startswith(prefix_to_remove):
                link_text = link_text[len(prefix_to_remove):]

            link_text = link_text.replace("_", " ")

            charts.append((full_url, link_text))

        return charts