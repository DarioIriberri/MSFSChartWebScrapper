import re
from urllib.parse import urljoin
from base_web_scrapper import BaseAIPScraper

URL = "https://nats-uk.ead-it.com/cms-nats/opencms/en/Publications/AIP/"


class UKScraper(BaseAIPScraper):
    """Scraper for UK eAIP aerodrome charts hosted on NATS Aurora."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.allowed_tokens = (
            "AERODROME CHART",
            "PARKING",
            "DOCKING",
            "GROUND MOVEMENT",
            "SID",
            "STAR",
            "APPROACH CHART",
            "APPROACH TRANSITIONS",
            "VISUAL APPROACH",
            "VISUAL CIRCUIT",
        )
        self.excluded_tokens = (
            "MINIMUM ALTITUDE",
            "CODING TABLE",
            "TEXT",
            "STAND COORDINATES",
            "HOLDING AREAS",
            "DE-ICING",
            "VRPS",
            "LOCAL FLYING",
            "HELICOPTER",
            "WITHOUT RADAR CONTROL",
            "INITIAL APPROACH PROCEDURES",
        )

    def get_icao_prefixes(self) -> tuple:
        return ("EG",)

    def get_current_url(self, page) -> str:
        page.goto(URL, wait_until="domcontentloaded", timeout=30000)

        href = (
            page.locator("a[href*='/htmlAIP/Publications/'][href*='index-en-GB.html']")
            .first.get_attribute("href")
            or ""
        ).strip()
        full_url = urljoin(page.url or URL, href)

        marker = "/htmlAIP/Publications/"
        tail = "/html/index-en-GB.html"
        if marker in full_url and tail in full_url:
            cycle = full_url.split(marker, 1)[1].split(tail, 1)[0]
            if cycle and "/" not in cycle:
                return f"https://www.aurora.nats.co.uk/htmlAIP/Publications/{cycle}/html/eAIP/"

        raise RuntimeError(f"No se pudo extraer el ciclo AIRAC desde {full_url}")

    def setup_session(self, page):
        page.set_extra_http_headers({
            "Accept-Language": "en-GB,en;q=0.9",
        })
        self.current_url = self.get_current_url(page)

    def _collect_from_scope(self, scope, base_url: str, icao: str, seen_urls: set, charts: list):
        last_title = ""
        rows = scope.locator("tr").all()

        for row in rows:
            paragraphs = row.locator("p").all()
            if paragraphs:
                p_text = " ".join((paragraphs[0].inner_text() or "").split()).strip()
                if p_text and not re.fullmatch(rf"AD\s*2\.{re.escape(icao)}-\d+(?:-\d+)?", p_text, re.I):
                    last_title = p_text

            anchors = row.locator("a[href]").all()
            for locator in anchors:
                href = (locator.get_attribute("href") or "").strip()
                if not href or href.startswith(("#", "javascript:", "mailto:")):
                    continue

                link_text = " ".join((locator.inner_text() or "").split()).strip()
                is_ad_chart = bool(re.search(rf"AD\s*2\.{re.escape(icao)}-\d+(?:-\d+)?", link_text, re.I))
                is_pdf = bool(re.search(r"\.pdf(?:$|[?#])", href, re.I))
                if not (is_ad_chart or is_pdf):
                    continue

                full_url = urljoin(base_url, href)
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                title = last_title or link_text

                charts.append((full_url, title))

    def process_airport(self, page, icao: str):
        icao = (icao or "").strip().upper()
        aerodrome_url = urljoin(self.current_url, f"EG-AD-2.{icao}-en-GB.html")

        response = page.goto(aerodrome_url, wait_until="domcontentloaded", timeout=30000)
        try:
            page.wait_for_selector("a[href*='.pdf']", timeout=5000)
        except Exception:
            page.wait_for_timeout(1500)

        current_url = page.url or aerodrome_url
        if response is not None and response.status >= 400:
            return []

        charts = []
        seen_urls = set()

        self._collect_from_scope(page, current_url, icao, seen_urls, charts)

        return charts