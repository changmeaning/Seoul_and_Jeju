# 서울·제주 아파트 전월세 CSV 수집 및 요약

국토교통부 실거래가 공개시스템의 자료제공 화면을 Selenium으로 열어 서울특별시와 제주특별자치도의 아파트 전월세 CSV를 내려받고, 기간별 파일을 합친 뒤 월별 전세·월세 보증금 중앙값을 계산합니다. 공공데이터포털 API 키는 사용하지 않습니다.

## 수집 범위와 파일

- 계약일: 2015-06-01 ~ 2026-10-31
- 지역: 서울특별시 전체, 제주특별자치도 전체
- 유형: 아파트 전월세
- 자료제공 화면은 한 번에 최대 1년 범위이므로 지역별 12회, 총 24개 CSV를 받습니다.
- 원본: `../datas/rent_api_collector/source_csv/` 아래 지역·기간별 CSV
- 병합본: `../datas/rent_api_collector/seoul_jeju_apartment_rent_201506_202610.csv`
- 그래프용 월별 중앙값: `../datas/rental_transaction_deposit_medians_201506_202610.csv`

## 설치 및 실행 (Windows PowerShell)

```powershell
cd "C:\Users\bangu\OneDrive\Desktop\2026-2학기\컴퓨팅 탐색\기말프로젝트\rent_api_collector"
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python download_rent_data.py
```

Google Chrome이 설치되어 있어야 합니다. 최초 실행 시 Selenium Manager가 맞는 ChromeDriver를 준비합니다. 브라우저는 백그라운드로 실행되며, 국토교통부 자료제공 화면에서 지역·기간을 설정하고 CSV 다운로드를 반복합니다.

## 중단 후 재실행

`Ctrl+C`로 중단한 뒤 같은 명령을 다시 실행하면 `../datas/rent_api_collector/source_csv/`에 이미 존재하는 완료 파일은 건너뜁니다. 다시 실행하면 미완료 기간부터 이어받습니다. 각 다운로드 사이에는 1초 대기합니다.

## 그래프

월별 중앙값 파일의 보증금 단위는 만원입니다. 전세 그래프에서는 전세 건만, 월세 그래프에서는 월세 건의 보증금만 사용합니다. 원본 계약 행에서 월별·지역별 중앙값을 계산하며 빈 달은 빈 값으로 기록합니다. 가격지수와 실거래 보증금 중앙값은 서로 단위가 다르므로 그래프에서 좌측·우측 보조축으로 표시합니다.

## 자료 출처 및 유의사항

국토교통부 실거래가 공개시스템의 [조건별 자료제공](https://rt.molit.go.kr/pt/xls/xls.do) 화면에서 내려받은 자료입니다. 화면 안내에 따라 시도별 계약일자는 한 번에 최대 1년 범위로 조회합니다. 신고·해제 정보는 제공 시점에 따라 달라질 수 있습니다. Selenium 자동화는 사이트 화면이 바뀌면 선택자 조정이 필요할 수 있습니다.
