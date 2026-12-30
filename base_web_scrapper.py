from abc import ABC, abstractmethod
import time
import os
from pathlib import Path
import requests
import shutil
from urllib.parse import urlparse, unquote
from urllib.request import url2pathname
from playwright.sync_api import sync_playwright
import threading


class BaseAIPScraper(ABC):
    def __init__(self, base_dir, debug: bool, worker_id: int | None = None):
        self.base_dir = Path(base_dir)
        self.is_debug = debug
        self.worker_id = worker_id
        self.current_url = None
        self.allowed_tokens = ("ADC", "APDC", "GMC", "IAC", "SID", "STAR", "TRANSITION")
        self.excluded_tokens = ()
        self.last_stats: dict[str, object] = {
            "airports_total": 0,
            "airports_ok": 0,
            "airports_failed": 0,
            "failed_airports": [],
        }

    def _worker_tag(self) -> str:
        tid = threading.get_ident()
        w = str(self.worker_id) if self.worker_id is not None else "1"
        return f"[W{w} - T{tid}]"

    @abstractmethod
    def get_icao_prefixes(self) -> str:
        pass

    @abstractmethod
    def get_current_url(self, page) -> str:
        pass

    @abstractmethod
    def setup_session(self, page):
        pass

    @abstractmethod
    def process_airport(self, page, icao: str):
        pass

    def clean_name(self, text: str) -> str:
        normalized = text.replace("/", "-").replace("\\", "-")
        clean_str = "".join(
            c for c in normalized if c.isalnum() or c in (" ", "_", "-", ".")
        ).strip()
        return " ".join(clean_str.split())

    def _is_allowed_chart(self, title: str) -> bool:
        upper_title = (title or "").upper()
        # Drop tabular descriptions, FAS data blocks, and non-chart route sheets
        if self.excluded_tokens and any(
            bad.upper() in upper_title for bad in self.excluded_tokens
        ):
            return False

        if not self.allowed_tokens:
            return True

        return any(token.upper() in upper_title for token in self.allowed_tokens)

    def download_file(self, full_url: str, file_path: Path, page=None) -> bool:
        """Downloads a file over HTTP(S) or copies it directly when using a local file:// URL."""
        readable_url = unquote(full_url)
        tag = self._worker_tag()
        try:
            parsed = urlparse(full_url)
            if parsed.scheme == "file":
                local_source = Path(url2pathname(parsed.path))
                if not local_source.is_file():
                    print(f"  {tag} [FAIL] {file_path.name} -> Local file not found: {local_source}")
                    return False
                shutil.copy2(local_source, file_path)
                return True

            if page:
                response = page.request.get(full_url)
                if response.status == 200:
                    with open(file_path, "wb") as f:
                        f.write(response.body())
                    return True
                print(f"  {tag} [FAIL] {file_path.name} -> HTTP {response.status} ({readable_url})")
            else:
                response = requests.get(full_url, timeout=15, verify=True)
                if response.status_code == 200:
                    with open(file_path, "wb") as f:
                        f.write(response.content)
                    return True
                print(f"  {tag} [FAIL] {file_path.name} -> HTTP {response.status_code} ({readable_url})")
        except Exception as e:
            print(f"  {tag} [FAIL] {file_path.name} -> {e} ({readable_url})")

        return False

    def execute(self, headless=True, overwrite_charts=False, pause=1):
        tag = self._worker_tag()
        airports_total = 0
        failed_airports: list[str] = []
        self.last_stats = {
            "airports_total": 0,
            "airports_ok": 0,
            "airports_failed": 0,
            "failed_airports": [],
        }

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            context = browser.new_context()
            page = context.new_page()

            try:
                self.setup_session(page)
                prefix = self.get_icao_prefixes()

                for folder_name in os.listdir(self.base_dir):
                    charts_dir = self.base_dir / folder_name

                    if charts_dir.is_dir() and len(folder_name) >= 4:
                        icao = folder_name[:4].upper()

                        if not icao.startswith(prefix):
                            continue

                        airports_total += 1
                        print(f"{tag} Processing airport: {icao} ({folder_name})\n")

                        charts_dir.mkdir(exist_ok=True)
                        airport_failed = False

                        try:
                            charts = self.process_airport(page, icao)

                            # Build candidate list first so we don't touch existing PDFs if everything gets filtered out
                            candidates = []
                            seen_urls = set()
                            for full_url, desc_text in charts or []:
                                if not full_url or full_url in seen_urls:
                                    continue
                                seen_urls.add(full_url)

                                if desc_text:
                                    clean_filename = self.clean_name(desc_text)
                                    filename = f"{icao} {clean_filename}.pdf"
                                else:
                                    filename = full_url.split("/")[-1].split("?")[0]
                                    filename = self.clean_name(filename)
                                    if not filename.lower().endswith(".pdf"):
                                        filename = f"{icao}_chart_{len(candidates) + 1}.pdf"

                                if not self._is_allowed_chart(filename.upper()):
                                    continue

                                candidates.append((full_url, filename))

                            if not candidates:
                                existing_count = len(list(charts_dir.glob("*.pdf")))
                                print(
                                    f"{tag} Warning: no valid charts matched for {icao}; "
                                    f"keeping {existing_count} existing PDF(s).\n"
                                )
                                airport_failed = True
                            else:
                                downloaded_count = 0
                                skipped_count = 0
                                failed_count = 0
                                for full_url, filename in candidates:
                                    file_path = charts_dir / filename

                                    # Skip existing non-empty PDFs when overwrite is disabled
                                    if not overwrite_charts and file_path.exists() and file_path.stat().st_size > 0:
                                        print(f"{tag} [SKIPPED] {filename.upper()}")
                                        skipped_count += 1
                                        continue

                                    if self.is_debug:
                                        print(f"{tag} [DEBUG] {filename.upper()}")
                                        downloaded_count += 1
                                    elif self.download_file(full_url, file_path, page):
                                        print(f"{tag} [OK] {filename.upper()}")
                                        downloaded_count += 1
                                        time.sleep(pause)
                                    else:
                                        failed_count += 1

                                # Only mark as failed if every candidate failed (nothing saved or skipped)
                                if downloaded_count == 0 and skipped_count == 0:
                                    airport_failed = True

                                print(
                                    f"\n{tag} -> Done! {downloaded_count} saved, {skipped_count} skipped, "
                                    f"{failed_count} failed in {charts_dir}\n"
                                )

                        except Exception as e:
                            airport_failed = True
                            print(f"{tag} Error processing {icao}: {e}\n")

                        if airport_failed and icao not in failed_airports:
                            failed_airports.append(icao)
            finally:
                context.close()
                browser.close()

        print(f"{tag} Download process completed!")
        airports_failed = len(failed_airports)
        self.last_stats = {
            "airports_total": airports_total,
            "airports_ok": max(0, airports_total - airports_failed),
            "airports_failed": airports_failed,
            "failed_airports": failed_airports,
        }
        return self.last_stats