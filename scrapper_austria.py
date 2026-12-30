from urllib.parse import urljoin
import time
from pathlib import Path
from base_web_scrapper import BaseAIPScraper
from urllib.parse import urljoin
from bs4 import BeautifulSoup

# URL = "https://eaip.austrocontrol.at/lo/261030/"
URL = "https://eaip.austrocontrol.at/"


class AustriaScraper(BaseAIPScraper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.allowed_tokens = (
            "AERODROME CHART",
            "PARKING/DOCKING",
            "GROUND MOVEMENT",
            "SID",
            "STAR",
            "TRANSITION",
            "INSTRUMENT APPROACH",
            "VISUAL",
        )

    def get_icao_prefixes(self) -> tuple:
        return ("LO",)

    from urllib.parse import urljoin
    from bs4 import BeautifulSoup

    def get_current_url(self, page) -> str:
        page.goto(URL, wait_until="domcontentloaded")
        soup = BeautifulSoup(page.content(), "html.parser")
        row = soup.find("tr", class_="current")
        link = row.find("a", href=True) if row else None
        if not link:
            raise ValueError("Could not find current AIP URL on Austria portal.")

        final_url = urljoin(page.url, link["href"].strip())

        return final_url


    def setup_session(self, page):
        self.current_url = self.get_current_url(page)

    def process_airport(self, page, icao: str):
        aerodrome_url = urljoin(self.current_url, f"ad_2_{icao.lower()}.htm")
        page.goto(aerodrome_url, wait_until="networkidle", timeout=30000)
        # time.sleep(2)

        pdf_locators = page.locator("a[href*='.pdf']").all()
        charts = []

        for locator in pdf_locators:
            href = locator.get_attribute("href")
            if not href:
                continue

            full_url = urljoin(page.url, href)

            try:
                row = locator.locator("xpath=ancestor::tr[1]").first
                cells = row.locator("td")

                link_text = ""
                if cells.count() >= 2:
                    desc_cell = cells.nth(1)
                    italic = desc_cell.locator("i").first
                    if italic.count() > 0:
                        link_text = " ".join(italic.inner_text().split())

                    if not link_text:
                        link_text = " ".join(desc_cell.inner_text().split())

                if not link_text:
                    link_text = " ".join(locator.inner_text().split())
            except Exception:
                link_text = ""

            link_text = link_text.replace("_", " ").strip()
            charts.append((full_url, link_text))

        return charts