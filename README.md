# 서울과 제주 데이터 스토리 앱 실행 방법

Windows PowerShell에서 프로젝트 폴더로 이동한 뒤 아래 명령을 순서대로 실행합니다.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

브라우저에서 `http://localhost:8501`을 엽니다. 패키지 설치와 Streamlit 실행은 반드시 같은 가상환경을 활성화한 터미널에서 진행하세요. 그래야 `wordcloud` 등 설치한 모듈을 앱이 같은 Python에서 찾습니다.

PowerShell에서 가상환경 활성화가 차단되면 활성화를 생략하고 가상환경 Python을 직접 사용합니다.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

`.env` 파일은 프로젝트 폴더에 두며, 인증키가 포함되므로 공유하거나 제출하지 않습니다.


## GitHub 및 Streamlit Community Cloud 배포

- GitHub 저장소 루트에 `app.py`, `requirements.txt`, `datas/`, `images/`, `fonts/`, `static/`, `components/`, `source/population_dotmap_component.html`, `.streamlit/config.toml`을 함께 올립니다.
- Streamlit Community Cloud에서 저장소와 브랜치를 고른 뒤 실행 파일 경로로 `app.py`를 지정합니다.
- `.env`와 `.streamlit/secrets.toml`은 저장소에 올리지 않습니다. 배포 후 앱의 Secrets 설정에 다음 항목을 입력합니다.

```toml
DATA_GO_KR_SERVICE_KEY = "발급받은 인증키"
```

- `datas/rent_api_collector/`와 `datas/srtm_terrain_tiles/`는 앱 실행에 쓰지 않는 원자료라 `.gitignore`에서 제외합니다. 가공된 전월세 지표와 고도·인구 결과 파일은 `datas/` 바로 아래에 포함되어야 합니다.
