from __future__ import annotations

import csv
import os
import statistics
import sys
import time
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select, WebDriverWait

# ---------------------------- 사용자 설정 ----------------------------
START_DATE = date(2015, 6, 1)
END_DATE = date(2026, 10, 31)
DOWNLOAD_DELAY = 1.0  # 다운로드 사이 대기(초)
PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "datas" / "rent_api_collector"
# --------------------------------------------------------------------

BASE_URL = "https://rt.molit.go.kr/pt/xls/xls.do"
REGIONS = {"서울": "11000", "제주": "50000"}
DOWNLOAD_DIR = DATA_DIR / "source_csv"
COMBINED_CSV = DATA_DIR / "seoul_jeju_apartment_rent_201506_202610.csv"
SUMMARY_CSV = PROJECT_DIR / "datas" / "rental_transaction_deposit_medians_201506_202610.csv"


def make_periods(start: date, end: date) -> list[tuple[date, date]]:
    periods = []
    cursor = start
    while cursor <= end:
        try:
            next_year = cursor.replace(year=cursor.year + 1)
        except ValueError:  # Feb. 29
            next_year = cursor.replace(year=cursor.year + 1, day=28)
        period_end = min(next_year - timedelta(days=1), end)
        periods.append((cursor, period_end))
        cursor = period_end + timedelta(days=1)
    return periods


def standard_name(region: str, start: date, end: date) -> str:
    tag = "seoul" if region == "서울" else "jeju"
    return f"{tag}_apartment_rent_{start:%Y%m}_{end:%Y%m}.csv"


def create_driver() -> webdriver.Chrome:
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1500,1100")
    options.add_experimental_option("prefs", {
        "download.default_directory": str(DOWNLOAD_DIR),
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True,
    })
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(60)
    driver.execute_cdp_cmd("Browser.setDownloadBehavior", {
        "behavior": "allow", "downloadPath": str(DOWNLOAD_DIR)
    })
    return driver


def wait_for_download(before: set[Path], timeout: int = 300) -> Path:
    deadline = time.time() + timeout
    last_report = 0.0
    while time.time() < deadline:
        pending = list(DOWNLOAD_DIR.glob("*.crdownload"))
        candidates = [p for p in DOWNLOAD_DIR.glob("*.csv") if p not in before and p.is_file()]
        if candidates and not pending:
            return max(candidates, key=lambda p: p.stat().st_mtime)
        now = time.time()
        if now - last_report >= 15:
            print(f"[다운로드 대기] 새 CSV {len(candidates)}개, 진행 중 {len(pending)}개", flush=True)
            last_report = now
        time.sleep(1.0)
    raise TimeoutException("CSV 다운로드를 제한 시간 안에 확인하지 못했습니다.")


def download_one(driver: webdriver.Chrome, region: str, sido_code: str,
                 start: date, end: date) -> Path:
    target = DOWNLOAD_DIR / standard_name(region, start, end)
    if target.exists() and target.stat().st_size > 100:
        print(f"[건너뜀] {region} {start:%Y-%m}~{end:%Y-%m}: 이미 다운로드됨", flush=True)
        return target

    print(f"[준비] {region} {start:%Y-%m}~{end:%Y-%m} 페이지 열기", flush=True)
    driver.get(BASE_URL)
    wait = WebDriverWait(driver, 45)
    wait.until(lambda d: len(Select(d.find_element(By.ID, "srhSidoCd")).options) > 1)
    driver.execute_script("fnRtToLr('2')")  # 전월세
    wait.until(lambda d: d.find_element(By.ID, "srhDelngSecd").get_attribute("value") == "2")

    Select(driver.find_element(By.ID, "srhSidoCd")).select_by_value(sido_code)
    wait.until(lambda d: len(Select(d.find_element(By.ID, "srhSggCd")).options) > 1)
    # 시군구를 '전체'로 두어 서울 25개 구 또는 제주 2개 시를 한 번에 받습니다.
    Select(driver.find_element(By.ID, "srhSggCd")).select_by_value("")

    from_input = driver.find_element(By.ID, "srhFromDt")
    to_input = driver.find_element(By.ID, "srhToDt")
    from_input.clear()
    from_input.send_keys(start.isoformat())
    to_input.clear()
    to_input.send_keys(end.isoformat())

    before = set(DOWNLOAD_DIR.glob("*.csv"))
    print(f"[요청] {region} {start:%Y-%m}~{end:%Y-%m} CSV 다운로드", flush=True)
    driver.execute_script("fnCSVDown()")
    print("[대기] 다운로드 파일 생성 확인", flush=True)
    downloaded = wait_for_download(before)
    print(f"[파일 확인] {downloaded.name}", flush=True)
    if target.exists():
        target.unlink()
    os.replace(downloaded, target)

    # The site's iframe-based download helper may leave this auxiliary file.
    # Only remove the known helper artifact from this dedicated download folder.
    for helper in DOWNLOAD_DIR.glob("downloads*.htm"):
        try:
            helper.unlink()
        except OSError:
            pass
    print(f"[완료] {region} {start:%Y-%m-%d}~{end:%Y-%m-%d}: {target.stat().st_size:,} bytes", flush=True)
    time.sleep(DOWNLOAD_DELAY)
    return target


def open_csv(path: Path):
    for encoding in ("cp949", "utf-8-sig", "euc-kr"):
        try:
            stream = path.open("r", encoding=encoding, newline="")
            # Probe first line to reject a mismatched encoding before returning.
            stream.readline()
            stream.seek(0)
            return stream
        except UnicodeDecodeError:
            try:
                stream.close()
            except UnboundLocalError:
                pass
    raise UnicodeError(f"CSV 문자 인코딩을 판별하지 못했습니다: {path.name}")


def month_keys(start: date, end: date) -> Iterable[str]:
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        yield f"{year:04d}{month:02d}"
        month += 1
        if month == 13:
            year += 1
            month = 1


def combine_and_summarize(files: list[tuple[str, Path]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    combined_tmp = COMBINED_CSV.with_suffix(".csv.tmp")
    summary_tmp = SUMMARY_CSV.with_suffix(".csv.tmp")
    headers: list[str] | None = None
    deposits: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    counts: dict[tuple[str, str, str], int] = defaultdict(int)

    with combined_tmp.open("w", encoding="utf-8-sig", newline="") as out:
        writer = None
        for region, path in files:
            with open_csv(path) as src:
                reader = csv.reader(src)
                file_header = None
                for row in reader:
                    if row and row[0].strip().upper() == "NO":
                        file_header = [item.strip() for item in row]
                        break
                if file_header is None:
                    raise ValueError(f"거래내역 열 제목을 찾을 수 없습니다: {path.name}")
                if headers is None:
                    headers = file_header
                    writer = csv.writer(out)
                    writer.writerow(["비교지역", *headers])
                elif file_header != headers:
                    raise ValueError(f"CSV 파일 간 열 구성이 다릅니다: {path.name}")

                # This MOLIT export schema places rent type, contract YYYYMM,
                # deposit and monthly rent in columns 6, 8, 10 and 11.
                for row in reader:
                    if not row or len(row) < 12 or not row[0].strip().isdigit():
                        continue
                    writer.writerow([region, *row])
                    rent_type = row[6].strip()
                    month = row[8].strip()
                    if len(month) == 5 and month.isdigit():
                        month = month[:4] + "0" + month[4:]
                    if len(month) != 6 or not month.isdigit() or rent_type not in {"전세", "월세"}:
                        continue
                    raw_deposit = row[10].strip().replace(",", "")
                    if not raw_deposit:
                        continue
                    try:
                        deposit = int(float(raw_deposit))
                    except ValueError:
                        continue
                    deposits[(region, month, rent_type)].append(deposit)
                    counts[(region, month, rent_type)] += 1
        if headers is None:
            raise ValueError("병합할 CSV 파일이 없습니다.")

    os.replace(combined_tmp, COMBINED_CSV)

    with summary_tmp.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["region", "month", "jeonse_deposit_median_manwon", "jeonse_count",
                         "monthly_deposit_median_manwon", "monthly_count"])
        for month in month_keys(START_DATE, END_DATE):
            for region in REGIONS:
                jeonse = deposits.get((region, month, "전세"), [])
                monthly = deposits.get((region, month, "월세"), [])
                writer.writerow([
                    region, f"{month[:4]}-{month[4:]}",
                    f"{statistics.median(jeonse):.1f}" if jeonse else "",
                    counts.get((region, month, "전세"), 0),
                    f"{statistics.median(monthly):.1f}" if monthly else "",
                    counts.get((region, month, "월세"), 0),
                ])
    os.replace(summary_tmp, SUMMARY_CSV)
    print(f"[병합 완료] {COMBINED_CSV}", flush=True)
    print(f"[월별 중앙값 완료] {SUMMARY_CSV}", flush=True)


def main() -> int:
    periods = make_periods(START_DATE, END_DATE)
    if len(periods) != 12:
        raise RuntimeError(f"예상한 12개 기간 대신 {len(periods)}개 기간이 생성됐습니다.")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    files: list[tuple[str, Path]] = []
    driver = create_driver()
    try:
        for region, sido_code in REGIONS.items():
            for start, end in periods:
                path = download_one(driver, region, sido_code, start, end)
                files.append((region, path))
    finally:
        driver.quit()
    combine_and_summarize(files)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
