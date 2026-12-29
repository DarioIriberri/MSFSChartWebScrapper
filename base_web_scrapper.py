from abc import ABC, abstractmethod
import time
import os
from pathlib import Path
import requests
import shutil
from urllib.parse import urlparse
from urllib.request import url2pathname
from playwright.sync_api import sync_playwright


class BaseAIPScraper(ABC):
    def __init__(self, base_dir, debug: bool):
        self.base_dir = Path(base_dir)
        self.is_debug = debug
        self.allowed_tokens = ("ADC", "APDC", "GMC", "IAC", "SID", "STAR", "TRANSITION")
        self.excluded_tokens = ()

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
        try:
            parsed = urlparse(full_url)
            if parsed.scheme == "file":
                local_source = Path(url2pathname(parsed.path))
                if not local_source.is_file():
                    print(f"  Local file not found: {local_source}")
                    return False
                shutil.copy2(local_source, file_path)
                return True

            if page:
                response = page.request.get(full_url)
                if response.status == 200:
                    with open(file_path, "wb") as f:
                        f.write(response.body())
                    return True
            else:
                response = requests.get(full_url, timeout=15, verify=True)
                if response.status_code == 200:
                    with open(file_path, "wb") as f:
                        f.write(response.content)
                    return True
        except Exception as e:
            print(f"  Error downloading {full_url}: {e}")

        return False

    def execute(self, headless=True, overwrite_charts=False, pause=1):
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            context = browser.new_context()
            page = context.new_page()

            self.setup_session(page)

            prefix = self.get_icao_prefixes()

            for folder_name in os.listdir(self.base_dir):
                charts_dir = self.base_dir / folder_name

                if charts_dir.is_dir() and len(folder_name) >= 4:
                    icao = folder_name[:4].upper()

                    if not icao.startswith(prefix):
                        continue

                    print(f"Processing airport: {icao} ({folder_name})\n")

                    existing_pdfs = list(charts_dir.glob("*.pdf")) if charts_dir.exists() else []

                    # --- CHECK IF CHARTS FOLDER EXISTS AND IS NOT EMPTY ---
                    if existing_pdfs and not overwrite_charts:
                        print(f"Skipping {icao} ({folder_name}): Charts folder already contains files.\n")
                        continue
                    # ------------------------------------------
                    charts_dir.mkdir(exist_ok=True)

                    try:
                        charts = self.process_airport(page, icao)

                        # Build candidate list first so we don't wipe existing PDFs if everything gets filtered out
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

                        if self.is_debug:
                            print(f"Debug is on, won't delete anything.\n")
                        else:
                            if overwrite_charts and existing_pdfs:
                                if candidates:
                                    deleted_count = 0
                                    for pdf_file in existing_pdfs:
                                        try:
                                            pdf_file.unlink()
                                            deleted_count += 1
                                        except OSError as del_err:
                                            print(f"  Warning: could not delete {pdf_file.name}: {del_err}")
                                    print(f"Removed {deleted_count} existing PDF(s) in {charts_dir} for refresh.")
                                else:
                                    print(f"Warning: no valid charts matched for {icao}; keeping {len(existing_pdfs)} existing PDF(s).\n")
                                    continue

                        downloaded_count = 0
                        for full_url, filename in candidates:
                            print(filename.upper())
                            file_path = charts_dir / filename

                            if self.is_debug:
                                downloaded_count += 1
                            elif self.download_file(full_url, file_path, page):
                                downloaded_count += 1
                                time.sleep(pause)

                        print(f"\n-> Success! {downloaded_count} charts saved in {charts_dir}\n")

                    except Exception as e:
                        print(f"Error processing {icao}: {e}\n")

            browser.close()
            print("Download process completed!")