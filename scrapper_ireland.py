import re
from urllib.parse import urljoin
from base_web_scrapper import BaseAIPScraper

# AIRAC_CYCLE = "2026-11-26-AIRAC"
# BASE_EAIP_URL = f"https://www.airnav.ie/AIRAC/{AIRAC_CYCLE}/html/eAIP/"
URL = "https://www.airnav.ie/air-traffic-management/aeronautical-information-management"


class IrelandScraper(BaseAIPScraper):
    """Scraper for Ireland eAIP aerodrome charts hosted on AirNav Ireland."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.allowed_tokens = (
            "AERODROME CHART",
            "PARKING",
            "DOCKING",
            "GROUND MOVEMENT",
            "SID",
            "STAR",
            "DEPARTURE",
            "ARRIVAL",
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
            "OBSTACLE",
            "TERRAIN",
            "WITHOUT RADAR CONTROL",
            "INITIAL APPROACH PROCEDURES",
        )

    def get_icao_prefixes(self) -> tuple:
        return ("EI",)

    def get_current_url(self, page) -> str:
        page.goto(URL, wait_until="domcontentloaded", timeout=30000)

        locator = page.locator("a[href*='/AIRAC/']")
        count = locator.count()
        marker = "/AIRAC/"

        for i in range(count):
            href = (locator.nth(i).get_attribute("href") or "").strip()
            if not href:
                continue
            full_url = urljoin(page.url or URL, href)
            if marker not in full_url:
                continue

            after_marker = full_url.split(marker, 1)[1]
            cycle = after_marker.split("/", 1)[0].strip()
            if cycle.endswith("-AIRAC"):
                return f"https://www.airnav.ie/AIRAC/{cycle}/html/eAIP/"

        return URL

    def setup_session(self, page):
        self.current_url = self.get_current_url(page)

    def _collect_from_scope(self, scope, base_url: str, icao: str, seen_urls: set, charts: list):
        last_title = ""
        code_re = re.compile(rf"AD\s*2\.{re.escape(icao)}-\d+(?:-\d+)?", re.I)
        rows = scope.locator("tr").all()

        for row in rows:
            # Skip hidden/duplicate eAIP markup blocks so they do not overwrite state
            if row.locator("xpath=ancestor::*[contains(concat(' ', normalize-space(@class), ' '), ' HideInHTML ')]").count() > 0:
                continue

            # Prefer <p> if present, otherwise fall back to the first non-link text cell in the row
            title_candidate = ""
            paragraphs = row.locator("p").all()
            if paragraphs:
                title_candidate = " ".join((paragraphs[0].inner_text() or "").split()).strip()
            else:
                for cell in row.locator("td").all():
                    if cell.locator("a[href]").count() > 0:
                        continue
                    txt = " ".join((cell.inner_text() or "").split()).strip()
                    if txt:
                        title_candidate = txt
                        break

            if title_candidate and not code_re.fullmatch(title_candidate):
                last_title = title_candidate

            for locator in row.locator("a[href]").all():
                # Skip duplicate PDF links nested inside HideInHTML containers
                if locator.locator("xpath=ancestor::*[contains(concat(' ', normalize-space(@class), ' '), ' HideInHTML ')]").count() > 0:
                    continue

                href = (locator.get_attribute("href") or "").strip()
                if not href or href.startswith(("#", "javascript:", "mailto:")):
                    continue

                link_text = " ".join((locator.inner_text() or "").split()).strip()
                is_ad_chart = bool(code_re.search(link_text))
                is_pdf = bool(re.search(r"\.pdf(?:$|[?#])", href, re.I))
                if not (is_ad_chart or is_pdf):
                    continue

                full_url = urljoin(base_url, href)
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                title = last_title or link_text
                if "CODING TABLES" in title.upper():
                    continue

                charts.append((full_url, title))

    def process_airport(self, page, icao: str):
        icao = (icao or "").strip().upper()
        aerodrome_url = urljoin(self.current_url, f"EI-AD-2.{icao}-en-IE.html")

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

        # Scope to AD 2.24 when present to avoid picking up unrelated tables earlier in the page
        ad24_scope = page.locator("[id$='AD-2.24'], [id$='AD_2.24']").first
        scope = ad24_scope if ad24_scope.count() > 0 else page

        self._collect_from_scope(scope, current_url, icao, seen_urls, charts)

        return charts