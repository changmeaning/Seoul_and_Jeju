import base64
import csv
import html
import json
import math
import os
import re
import time
from datetime import datetime, timedelta, timezone
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlparse
import matplotlib.pyplot as plt
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import requests
from bs4 import BeautifulSoup
from wordcloud import WordCloud
from PIL import Image, ImageDraw
import folium
import streamlit as st
import streamlit.components.v1 as components

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "datas"
IMAGE_DIR = APP_DIR / "images"
FONT_DIR = APP_DIR / "fonts"
OX_GAME_COMPONENT_DIR = APP_DIR / "components" / "ox_quiz"
ox_game_component = components.declare_component(
    "seoul_jeju_ox_game", path=str(OX_GAME_COMPONENT_DIR)
)

def _load_project_env():
    env_path = APP_DIR / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("\"", "'"):
            value = value[1:-1]
        os.environ.setdefault(name.strip(), value)


_load_project_env()

st.set_page_config(page_title="서울과 제주, 도시와 섬을 데이터로 읽다", layout="wide")


st.markdown("""
<style>
@font-face {
  font-family: 'Gowun Dodum';
  src: url('/app/static/GowunDodum-Regular.ttf') format('truetype');
  font-style: normal;
  font-weight: 400;
  font-display: swap;
}
[data-testid="stMain"],
[data-testid="stMain"] * {
  font-family: 'Gowun Dodum', 'Malgun Gothic', sans-serif !important;
}
@keyframes quizFadeUp {
  from { opacity: 0; transform: translateY(14px); }
  to { opacity: 1; transform: translateY(0); }
}
[data-testid="stPlotlyChart"],
[data-testid="stPyplot"],
[data-testid="stVegaLiteChart"],
[data-testid="stIFrame"],
[data-testid="stImage"] {
  animation: quizFadeUp .55s ease both;
}
/* Keep the last rendered page at full brightness during slow reruns. */
[data-stale="true"] {
  opacity: 1 !important;
  filter: none !important;
}
[data-testid="stAppViewContainer"] {
  background: #ffffff;
  color: #111827;
}
[data-testid="stSidebar"] {
  border-right: 1px solid #e8eaf0;
}
.live-loading-copy {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  margin: 0.2rem 0 0.85rem;
  color: #475569;
  font-size: 1.06rem;
  font-weight: 650;
  letter-spacing: -0.015em;
}
.live-loading-spinner {
  display: inline-block;
  width: 1rem;
  height: 1rem;
  flex: 0 0 1rem;
  border: 2.5px solid #e5eaf2;
  border-top-color: #4d6fb9;
  border-right-color: #dc9148;
  border-radius: 50%;
  animation: liveLoadingSpin 0.8s linear infinite;
}
@keyframes liveLoadingSpin {
  to { transform: rotate(360deg); }
}
@keyframes liveLoadingDots {
  0%, 33% { content: "."; }
  33.01%, 66% { content: ".."; }
  66.01%, 100% { content: "..."; }
}
@media (prefers-reduced-motion: reduce) {
  .live-loading-dots::after { animation: none; content: "..."; }
}
.sidebar-brand-card {
  margin: 0.35rem 0 1.15rem;
  padding: 0.95rem 1rem 0.85rem;
  border: 1px solid #e7e9ef;
  border-radius: 14px;
  background: linear-gradient(145deg, #f6f9ff 0%, #ffffff 58%, #fff8ef 100%);
  box-shadow: 0 3px 12px rgba(17, 24, 39, 0.045);
}
.sidebar-brand-stripe {
  height: 5px;
  margin: -0.95rem -1rem 0.8rem;
  border-radius: 14px 14px 0 0;
  background: linear-gradient(90deg, #2F6BBD 0 50%, #E8893A 50% 100%);
}
.sidebar-brand-kicker {
  color: #697386;
  font-size: 0.66rem;
  font-weight: 750;
  letter-spacing: 0.13em;
}
.sidebar-brand-title {
  margin-top: 0.15rem;
  color: #161a22;
  font-size: 1.42rem;
  font-weight: 850;
  letter-spacing: -0.055em;
}
.sidebar-brand-subtitle {
  margin-top: 0.15rem;
  color: #5c6472;
  font-size: 0.8rem;
}
.sidebar-color-key {
  display: flex;
  gap: 0.9rem;
  margin-top: 0.8rem;
  color: #303643;
  font-size: 0.74rem;
}
.sidebar-color-item { display: inline-flex; align-items: center; gap: 0.32rem; }
.sidebar-color-dot { width: 0.58rem; height: 0.58rem; border-radius: 50%; display: inline-block; }
.sidebar-progress-card {
  margin-top: 0.85rem;
  padding: 0.7rem 0.8rem;
  border: 1px solid #e8eaf0;
  border-radius: 11px;
  background: #ffffff;
}
.sidebar-progress-card.is-complete {
  border-color: #b9dfca;
  background: #f1fbf5;
}
.sidebar-progress-card.is-complete .sidebar-progress-fill {
  background: linear-gradient(90deg, #39a875, #20865a);
}
.sidebar-progress-card.is-complete .sidebar-progress-title {
  color: #176b45;
}
.sidebar-progress-title {
  display: flex;
  justify-content: space-between;
  color: #343a46;
  font-size: 0.76rem;
  font-weight: 700;
}
.sidebar-progress-track {
  height: 0.38rem;
  margin-top: 0.5rem;
  overflow: hidden;
  border-radius: 99px;
  background: #e9edf3;
}
.sidebar-progress-fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #2F6BBD 0%, #7d95c8 48%, #E8893A 100%);
}

.sidebar-nav-heading {
  display: flex;
  align-items: flex-start;
  gap: 0.62rem;
  margin: 0.2rem 0 0.4rem;
  padding: 0.25rem 0 0.35rem;
}
.sidebar-nav-mark {
  flex: 0 0 0.22rem;
  height: 2.25rem;
  margin-top: 0.1rem;
  border-radius: 99px;
  background: linear-gradient(180deg, #2F6BBD 0 50%, #E8893A 50% 100%);
}
.sidebar-nav-title {
  color: #171a21;
  font-size: 1.02rem;
  line-height: 1.35;
  font-weight: 750;
  letter-spacing: -0.025em;
}
.sidebar-nav-hint {
  margin-top: 0.16rem;
  color: #737b89;
  font-size: 0.73rem;
  line-height: 1.4;
}
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] {
  gap: 0.22rem;
}
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label {
  min-height: 2.55rem;
  padding: 0.48rem 0.62rem;
  border: 1px solid transparent;
  border-radius: 10px;
  transition: background-color 140ms ease, border-color 140ms ease, transform 140ms ease;
}
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label:hover {
  background: #f4f7fb;
  border-color: #e5eaf2;
  transform: translateX(2px);
}
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label:has([aria-checked="true"]) {
  background: #fff6eb;
  border-color: #f0d4b5;
}
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label:has([aria-checked="true"]) p {
  color: #171a21;
  font-weight: 700;
}
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] [role="radio"][aria-checked="true"] > div:first-child {
  border-color: #E8893A !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] [role="radio"][aria-checked="true"] > div:first-child > div {
  background-color: #E8893A !important;
}
[data-testid="stHeading"] h1 {
  color: #111111;
  font-size: clamp(2rem, 3vw, 2.65rem);
  font-weight: 800;
  letter-spacing: -0.04em;
  line-height: 1.16;
  margin-bottom: 0.45rem;
}
[data-testid="stHeading"] h2 {
  color: #111111;
  font-size: clamp(1.45rem, 2.1vw, 1.8rem);
  font-weight: 750;
  letter-spacing: -0.025em;
  line-height: 1.25;
  margin-top: 1.8rem;
  margin-bottom: 0.65rem;
}
[data-testid="stHeading"] h3 {
  color: #111111;
  font-size: clamp(1.15rem, 1.6vw, 1.4rem);
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.3;
  margin-top: 1.2rem;
  margin-bottom: 0.55rem;
}
[data-testid="stHeading"] h4 {
  color: #111111;
  font-size: 1.12rem;
  font-weight: 700;
  margin-top: 0.85rem;
  margin-bottom: 0.45rem;
}
[data-testid="stPlotlyChart"], [data-testid="stImage"], [data-testid="stIFrame"] {
  margin-block: 0.2rem 0.7rem;
}
[data-testid="stIFrame"] { border-radius: 10px; overflow: hidden; }
@media (prefers-reduced-motion: reduce) {
  [data-testid="stPlotlyChart"],
  [data-testid="stPyplot"],
  [data-testid="stVegaLiteChart"],
  [data-testid="stIFrame"],
  [data-testid="stImage"] { animation: none; }
}
</style>
""", unsafe_allow_html=True)

TOPICS = [
    "개요",
    "사람들의 인식",
    "기본 정보 및 역사",
    "날씨와 기후",
    "지형과 인구",
    "교통과 주거",
]

st.sidebar.markdown(
    """
    <div class="sidebar-brand-card">
      <div class="sidebar-brand-stripe"></div>
      <div class="sidebar-brand-kicker">SEOUL × JEJU · DATA STORY</div>
      <div class="sidebar-brand-title">서울과 제주</div>
      <div class="sidebar-brand-subtitle">도시와 섬을 데이터로 읽다</div>
      <div class="sidebar-color-key">
        <span class="sidebar-color-item"><i class="sidebar-color-dot" style="background:#2F6BBD"></i>서울</span>
        <span class="sidebar-color-item"><i class="sidebar-color-dot" style="background:#E8893A"></i>제주</span>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)
st.sidebar.markdown(
    """
    <div class="sidebar-nav-heading">
      <span class="sidebar-nav-mark"></span>
      <div>
        <div class="sidebar-nav-title">소주제를 선택하세요</div>
        <div class="sidebar-nav-hint">관심 있는 주제를 눌러 탐험을 이어가세요.</div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)
selected_topic = st.sidebar.radio(
    "소주제를 선택하세요", TOPICS, index=0, label_visibility="collapsed"
)
if "_explored_topics" not in st.session_state:
    st.session_state["_explored_topics"] = set()
explored_topics = st.session_state["_explored_topics"]
if selected_topic in TOPICS[1:]:
    explored_topics.add(selected_topic)
explored_count = len(explored_topics.intersection(TOPICS[1:]))
exploration_complete = explored_count == len(TOPICS) - 1
progress_percent = explored_count / (len(TOPICS) - 1) * 100
progress_card_class = "sidebar-progress-card is-complete" if exploration_complete else "sidebar-progress-card"
progress_title = "탐험 완료!" if exploration_complete else "탐험 진행"
st.sidebar.markdown(
    f"""
    <div class="{progress_card_class}">
      <div class="sidebar-progress-title"><span>{progress_title}</span><span>{explored_count} / {len(TOPICS) - 1}</span></div>
      <div class="sidebar-progress-track"><div class="sidebar-progress-fill" style="width:{progress_percent:.1f}%"></div></div>
    </div>
    """,
    unsafe_allow_html=True,
)

previous_topic = st.session_state.get("_previous_selected_topic")
topic_changed = previous_topic is not None and previous_topic != selected_topic
st.session_state["_previous_selected_topic"] = selected_topic
if topic_changed:
    # A keyed container forces a fresh iframe mount on every topic transition.
    # This matters because inline scripts in an already-mounted HTML element may
    # not execute again when Streamlit only updates its contents.
    scroll_revision = st.session_state.get("_topic_scroll_revision", 0) + 1
    st.session_state["_topic_scroll_revision"] = scroll_revision
    scroll_html = """<!-- scroll revision: __REVISION__ -->
    <script>
    (() => {
      const scrollToTop = () => {
        try {
          const parentWindow = window.parent;
          const doc = parentWindow.document;
          const main = doc.querySelector('[data-testid="stMain"]')
            || doc.querySelector('section.main')
            || doc.querySelector('[data-testid="stAppViewContainer"]');
          if (main) {
            const start = main.scrollTop;
            const duration = 260;
            const began = parentWindow.performance.now();
            const step = (now) => {
              const progress = Math.min(1, (now - began) / duration);
              const eased = 1 - Math.pow(1 - progress, 3);
              main.scrollTop = start * (1 - eased);
              if (progress < 1) parentWindow.requestAnimationFrame(step);
            };
            parentWindow.requestAnimationFrame(step);
          }
          parentWindow.scrollTo({top: 0, left: 0, behavior: 'smooth'});
        } catch (error) {
          window.scrollTo({top: 0, left: 0, behavior: 'smooth'});
        }
      };
      [0, 80, 200, 360].forEach((delay) => window.setTimeout(scrollToTop, delay));
    })();
    </script>""".replace("__REVISION__", str(scroll_revision))
    with st.container(key=f"topic_scroll_reset_{scroll_revision}"):
        components.html(scroll_html, height=0, scrolling=False)


def _show_loading_message(slot):
    slot.markdown(
        '<div class="live-loading-copy" role="status" aria-live="polite">'
        '<span class="live-loading-spinner" aria-hidden="true"></span>'
        '정보를 불러오는 중입니다'
        '<span class="live-loading-dots" aria-hidden="true"></span>'
        '</div>',
        unsafe_allow_html=True,
    )


def show_remote_image(url, alt, height=None):
    safe_url = html.escape(url, quote=True)
    safe_alt = html.escape(alt, quote=True)
    height_style = f"height:{height}px;object-fit:cover;" if height else "height:auto;"
    st.markdown(
        f'<img src="{safe_url}" alt="{safe_alt}" loading="lazy" '
        f'style="display:block;width:100%;{height_style}border-radius:8px;">',
        unsafe_allow_html=True,
    )


def show_location_map(place):
    if place == "seoul":
        center = [37.5665, 126.9780]
        office = "서울특별시청"
        address = "서울특별시 중구 세종대로 110"
        coordinates = "37.5665°N, 126.9780°E"
        zoom = 10
        region = "서울특별시"
    else:
        center = [33.4890, 126.4983]
        office = "제주특별자치도청"
        address = "제주특별자치도 제주시 문연로 6"
        coordinates = "33.4890°N, 126.4983°E"
        zoom = 9
        region = "제주특별자치도"

    map_view = folium.Map(
        location=center,
        zoom_start=zoom,
        tiles="OpenStreetMap",
        control_scale=True,
        width="100%",
        height=430,
    )
    boundary_data = json.loads((DATA_DIR / "seoul_jeju_boundaries.geojson").read_text(encoding="utf-8"))
    boundary_feature = next(f for f in boundary_data["features"] if f["properties"]["name"] == region)
    folium.GeoJson(
        boundary_feature,
        name=f"{region} 경계",
        style_function=lambda feature: {
            "color": feature["properties"]["color"],
            "weight": 4,
            "fillColor": feature["properties"]["fillColor"],
            "fillOpacity": 0.24,
        },
        tooltip=folium.GeoJsonTooltip(fields=["name"], aliases=["행정구역"]),
    ).add_to(map_view)
    folium.Marker(
        location=center,
        tooltip=folium.Tooltip(f"<b>{office}</b><br>{address}", sticky=True),
        popup=folium.Popup(f"<b>{office}</b><br>주소: {address}<br>좌표: {coordinates}", max_width=300),
        icon=folium.Icon(color="red", icon="building", prefix="fa"),
    ).add_to(map_view)
    folium.LayerControl(collapsed=True).add_to(map_view)
    components.html(map_view.get_root().render(), height=455, scrolling=False)

def render_ox_quiz_game(quiz_questions):
    if "overview_ox_quiz_reset" not in st.session_state:
        st.session_state.overview_ox_quiz_reset = 0

    reset_id = st.session_state.overview_ox_quiz_reset
    result = ox_game_component(
        questions=quiz_questions,
        reset=reset_id,
        key="overview_ox_game",
    )
    if not isinstance(result, dict) or not result.get("finished"):
        return
    if result.get("reset") != reset_id:
        return

    answers = result.get("results", [])
    score = sum(bool(item.get("correct")) for item in answers)
    if score <= 2:
        message = "아직 서울과 제주에 대해 잘 모르시는군요! 함께 더 알아볼까요?"
    elif score <= 5:
        message = "서울과 제주에 대해 어느 정도 지식이 있으시군요! 시각화된 자료로 함께 살펴볼까요?"
    else:
        message = "서울과 제주 박사시군요! 구체적인 데이터로 함께 살펴볼까요?"

    st.markdown(f"## 최종 점수: {score} / {len(quiz_questions)}")
    st.markdown(f"### {message}")
    st.subheader("문제별 답변과 해설")
    for number, item in enumerate(answers, start=1):
        is_correct = bool(item.get("correct"))
        background = "#eaf7ee" if is_correct else "#fff0ef"
        border = "#a9d9b6" if is_correct else "#efb4b0"
        label = "정답" if is_correct else "오답"
        question = html.escape(str(item.get("question", "")))
        choice = html.escape(str(item.get("choice", "선택 없음")))
        answer = html.escape(str(item.get("answer", "")))
        explanation = html.escape(str(item.get("explanation", "")))
        st.markdown(
            f"""<div style="margin:.5rem 0;padding:.8rem 1rem;border:1px solid {border};
            border-radius:12px;background:{background};line-height:1.55">
            <strong>{number}. {label} · 내 답: {choice} · 정답: {answer}</strong><br>
            {question}<br><span style="color:#536174">해설: {explanation}</span></div>""",
            unsafe_allow_html=True,
        )

    if st.button("다시하기", type="primary", key="overview_ox_quiz_replay"):
        st.session_state.overview_ox_quiz_reset += 1
        st.rerun()


def render_overview():
    st.title("서울과 제주, 도시와 섬을 데이터로 읽다")
    st.write(
        "우리나라에서 가장 발전된 도시인 서울과 아름다운 자연의 관광지로 유명한 섬 제주, "
        "같은 한국에 있지만 너무나도 다른 서울과 제주를 다양한 영역에서 데이터로 비교해 보자!"
    )
    st.write(
        "먼저 밑에 있는 OX 퀴즈를 풀어보며 자신의 지식을 점검해 보세요! 그 후, 사람들의 인식, "
        "기본 정보 및 역사, 날씨와 기후, 지형과 인구, 그리고 교통과 주거까지 다양한 영역에 걸친 "
        "시각화 자료를 왼쪽 사이드바에서 골라서 탐색해 보세요!"
    )

    quiz_questions = [
        {
            "text": "서울시는 제주도보다 인구가 10배 이상 많다.", "answer": "O",
            "explanation": "2025년 주민등록인구 기준 서울은 약 930만 명, 제주는 약 66만 명으로 10배가 넘습니다.",
        },
        {
            "text": "제주도는 서울시보다 면적이 3배 이상 넓다.", "answer": "O",
            "explanation": "제주 면적은 약 1,850㎢, 서울은 약 605㎢로 제주가 3배 이상 넓습니다.",
        },
        {
            "text": "시·도 청사의 좌표 기준, 서울시가 제주도보다 더 동쪽에 있다.", "answer": "O",
            "explanation": "서울시청의 경도(약 126.978°E)가 제주도청(약 126.498°E)보다 큽니다.",
        },
        {
            "text": "제주도는 서울보다 여름철에 비가 많이 온다.", "answer": "X",
            "explanation": "프로젝트에서 비교한 2025년 월별 강수량 자료에서는 여름철 서울의 강수량이 더 많았습니다.",
        },
        {
            "text": "서울시는 인구수가 최근 15년간 계속 증가하고 있다.", "answer": "X",
            "explanation": "프로젝트의 2010~2025년 인구 추세 자료에서 서울 인구는 전반적으로 감소했습니다.",
        },
        {
            "text": "서울시는 제주도보다 세대당 소유하고 있는 자동차 개수가 많다.", "answer": "X",
            "explanation": "2024년 자료에서 서울은 약 0.71대, 제주는 약 2.27대로 제주가 더 많습니다.",
        },
        {
            "text": "제주도는 서울보다 아파트에 거주하는 가구 비율이 높다.", "answer": "X",
            "explanation": "2025년 일반가구 기준 아파트 거주 비율은 서울 약 46.1%, 제주 약 26.8%입니다.",
        },
    ]
    render_ox_quiz_game(quiz_questions)

    st.subheader("어떤 데이터를 볼 수 있나요?")
    topics = [
        ("사람들의 인식", "뉴스·온라인 텍스트의 키워드, 워드클라우드, 가보고 싶은 지역 순위"),
        ("기본 정보와 역사", "인구·인구밀도·면적·GRDP·행정구역 지도, 서울과 제주의 주요 변천"),
        ("오늘의 날씨와 기후", "기상청 단기 예보와 장기간의 평균기온·강수량·습도 비교"),
        ("지형과 인구", "지형도·산·하천과 인구 변화·분포, 행정구역별 평균 해발고도와 인구밀도 관계"),
        ("교통과 주거", "자동차 보유, 대중교통 접근성, 도로, 주택 매매·전월세 관련 지표"),
    ]
    for name, description in topics:
        st.markdown(f"- **{name}** — {description}")

def render_basic_and_history():
    st.title("기본 정보 및 역사")

    seoul_map, jeju_map = st.columns(2, gap="medium")
    with seoul_map:
        st.subheader("서울특별시")
        show_location_map("seoul")
        st.markdown(
            "**인구수:** 9,299,548명 (2025년 12월 주민등록인구)  \n"
            "**인구 밀도:** 약 15,366명/km² (2025년 인구 ÷ 2025년 면적)  \n"
            "**GRDP:** 575.0조 원 (2024년 명목)  \n"
            "**면적:** 605.2km² (2025년 말)  \n"
            "**시청:** 중구 세종대로 110  \n"
            "**시청 좌표:** 약 37.5665°N, 126.9780°E  \n"
            "**시장:** 오세훈 (2026년 11월 기준)"
        )
    with jeju_map:
        st.subheader("제주특별자치도")
        show_location_map("jeju")
        st.markdown(
            "**인구수:** 664,792명 (2025년 12월 주민등록인구)  \n"
            "**인구 밀도:** 약 359명/km² (2025년 인구 ÷ 2025년 면적)  \n"
            "**GRDP:** 약 26.93조 원 (2024년 명목)  \n"
            "**면적:** 1,850.1km² (2025년 말)  \n"
            "**도청:** 제주시 문연로 6  \n"
            "**도청 좌표:** 약 33.4890°N, 126.4983°E  \n"
            "**도지사:** 위성곤 (2026년 11월 기준)"
        )

    st.caption(
        r"\* 인구: 행정안전부 주민등록인구(외국인 제외) 기준"
        "/ GRDP(지역내총생산): 일정 기간 한 지역 안에서 이루어진 생산활동으로 만들어진 부가가치를 합산한 지표"
    )

    st.subheader("행정구역 지도")
    seoul_admin, jeju_admin = st.columns(2, gap="medium")
    with seoul_admin:
        st.image(str(IMAGE_DIR / "map_seoul_gu.png"), width="stretch")
    with jeju_admin:
        st.image(str(IMAGE_DIR / "map_jeju_eup_myeon_aligned.png"), width="stretch")

    seoul_events = [
        ("1394", "조선의 수도, 한양", "조선 왕조가 한양으로 도읍을 옮기며 오늘날 서울의 수도 역사가 시작됩니다.",
         "https://mediahub.seoul.go.kr/uploads/mediahub/2025/08/mxmLKyxGAeTtsptujolrXvzlaphblOzI.JPG",
         "https://mediahub.seoul.go.kr/archives/2015379", "서울시 미디어허브 · 서울역사박물관 전시 사진"),
        ("1946", "서울특별자유시", "서울이 경기도에서 분리되어 특별자유시가 되었고, 1949년 서울특별시로 이름이 바뀝니다.",
         "https://cdn2.picryl.com/photo/1949/12/31/seoul-in-1949-27-8f9e01-640.jpg",
         "https://theme.archives.go.kr/next/organ/organBasicInfo.do?code=OG0036548", "사진: Picryl(1949년 서울) · 연혁: 국가기록원"),
        ("1963", "서울의 큰 경계 확장", "경기도의 여러 지역이 편입되며 서울의 면적이 크게 넓어졌습니다.",
         "https://contents.history.go.kr/data/img/ta/ta_e51/ta_e51_0380_01.jpg",
         "https://contents.history.go.kr/mobile/ta/view.do?levelId=ta_e51_0020_0030_0010", "사진: 우리역사넷 · 행정구역 변천 지도"),
        ("1995", "25개 자치구 체계", "강북구·광진구·금천구가 설치되며 현재와 같은 25개 자치구 체계가 완성됩니다.",
         "https://img.hankyung.com/photo/202311/AD.35028029.1.jpg",
         "https://archives.seoul.go.kr/contents/slchranking", "사진: 한국경제 · 행정구역 연혁: 서울기록원"),
    ]
    jeju_events = [
        ("1946", "제주도 설치", "제주가 전라남도에서 분리되어 독립된 도(道)로 설치됩니다.",
         "https://www.jejunews.com/news/photo/202012/2177315_198975_320.jpg",
         "https://www.law.go.kr/LSW/lsInfoP.do?ancYnChk=&chrClsCd=010202&efYd=19460801&lsiSeq=63049&urlMode=lsInfoP", "사진: 제주일보 · 법령: 국가법령정보센터"),
        ("1948–54", "제주4·3과 공동체의 상흔", "제주4·3은 주민과 지역사회에 큰 상흔을 남긴 역사입니다. 기억과 평화·화해의 노력도 이어지고 있습니다.",
         "https://api.cdn.visitjeju.net/photomng/imgpath/202110/28/f578854d-6c41-47a6-8bb3-3fbd4519d089.jpg",
         "https://www.visitjeju.net/en/themtour/view?contentsid=CNTS_000000000021602&m=", "사진: Visit Jeju · 제주4·3평화공원 추념 공간"),
        ("1981", "서귀포시 설치", "서귀읍과 중문면이 통합되어 서귀포시가 설치되면서 제주 남부의 도시 중심지가 형성됩니다.",
         "https://img.khan.co.kr/spko/storytelling/2021/publicdesign/jeju/old_5.jpg",
         "https://archive.much.go.kr/data/01/folderView.do?idnbr=2020033917&jobdirSeq=1647", "사진: 경향신문 · 연혁: 대한민국역사박물관"),
        ("2006", "제주특별자치도 출범", "특별자치도가 출범하고, 제주시·서귀포시 두 행정시 중심의 현재 행정체제로 바뀝니다.",
         "https://cdn.cctoday.co.kr/news/photo/202408/2199549_641932_4524.jpg",
         "https://archive.much.go.kr/data/01/folderView.do?idnbr=2020033917&jobdirSeq=1647", "사진: 충청투데이 · 연혁: 대한민국역사박물관"),
    ]

    def timeline_row(label, events):
        st.subheader(label)
        cards = st.columns(4)
        for card, event in zip(cards, events):
            year, title, description, image_url, _source_url, _credit = event
            with card:
                show_remote_image(image_url, f"{year}년 {title}", height=118)
                st.markdown(
                    f'<div style="border-top:2px solid #a65442;padding-top:8px;margin-top:8px;">'
                    f'<div style="font-size:1.45rem;font-weight:750;color:#a34f3e;">{html.escape(year)}</div>'
                    f'<div style="font-weight:700;margin-top:2px;">{html.escape(title)}</div>'
                    f'<p style="font-size:0.9rem;line-height:1.5;margin:4px 0 0;">{html.escape(description)}</p>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

    timeline_row("서울의 변천", seoul_events)
    timeline_row("제주의 변천", jeju_events)


def crawl_naver_news(query):
    """최근 네이버 뉴스 검색 결과의 제목과 설명문을 가져옵니다."""
    url = "https://search.naver.com/search.naver"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
    }
    articles, seen = [], set()
    try:
        # Collect up to 100 results across ten Naver result pages.
        for page in range(10):
            response = requests.get(
                url,
                params={"where": "news", "ie": "utf8", "sm": "nws_hty", "query": query, "start": 1 + page * 10},
                headers=headers,
                timeout=15,
            )
            response.raise_for_status()
            soup = BeautifulSoup(response.content, "html.parser")
            headlines = soup.select("span.sds-comps-text-type-headline1")
            for headline in headlines:
                # The current Naver page nests each article in a vertical layout.
                # Parse each headline once instead of treating nested layout blocks
                # as separate article cards.
                card = headline.find_parent("div", class_="sds-comps-vertical-layout")
                if card is None:
                    card = headline.parent
                title = " ".join(headline.get_text(" ", strip=True).split())
                if query not in title:
                    continue
                title_anchor = headline.find_parent("a", href=True)
                if title_anchor is None:
                    title_anchor = card.select_one("a[nocr='1'][href]")
                if title_anchor is None:
                    title_anchor = card.select_one("a[href]")
                link = title_anchor.get("href", "") if title_anchor else ""
                if not title or not link.startswith("http") or link in seen:
                    continue

                desc_nodes = card.select(
                    "span.sds-comps-text-type-body1, "
                    ".sds-comps-text-type-body, .news_dsc, .api_txt_lines"
                )
                description = " ".join(
                    " ".join(node.get_text(" ", strip=True).split())
                    for node in desc_nodes
                ).strip()
                press_node = card.select_one(
                    ".sds-comps-profile-info-title span.sds-comps-text-type-body2, "
                    ".sds-comps-profile-source"
                )
                press = (
                    press_node.get_text(" ", strip=True)
                    if press_node else urlparse(link).netloc.removeprefix("www.")
                )
                date_node = card.select_one(
                    ".sds-comps-profile-info, .info_group, time"
                )
                published = date_node.get_text(" ", strip=True) if date_node else ""
                articles.append({
                    "title": title,
                    "url": link,
                    "source": press,
                    "published": published,
                    "description": description,
                })
                seen.add(link)

            # Compatibility fallback for older Naver News result markup.
            if not headlines:
                for anchor in soup.select("a.news_tit"):
                    title = " ".join(anchor.get_text(" ", strip=True).split())
                    if query not in title:
                        continue
                    link = anchor.get("href", "")
                    if not title or not link.startswith("http") or link in seen:
                        continue
                    parent = anchor.parent.parent if anchor.parent else None
                    desc = parent.select_one(".news_dsc, .api_txt_lines") if parent else None
                    description = desc.get_text(" ", strip=True) if desc else ""
                    articles.append({
                        "title": title,
                        "url": link,
                        "source": urlparse(link).netloc.removeprefix("www."),
                        "published": "",
                        "description": description,
                    })
                    seen.add(link)
            # Pace every page request to avoid triggering Naver throttling.
            if page < 9:
                time.sleep(0.6)

        error = "" if articles else (
            f"‘{query}’ 제목에 지역명이 포함된 네이버 뉴스가 없습니다. "
            "잠시 후 다시 시도해 주세요."
        )
        return {"articles": articles[:100], "error": error}
    except requests.RequestException as exc:
        # Keep already collected results if a later page times out or is rate-limited.
        if articles:
            return {
                "articles": articles[:100],
                "error": f"네이버 응답이 중간에 끊겨 {len(articles)}건만 수집했습니다. 잠시 후 새로고침해 주세요.",
            }
        return {
            "articles": [],
            "error": f"네이버 뉴스에 연결하지 못했습니다 ({type(exc).__name__}). 인터넷 연결이나 네이버 응답을 확인해 주세요.",
        }


def keyword_frequencies(articles, query):
    stopwords = {
        "서울", "제주", "서울시", "제주도", "제주시", "서귀포", "지역", "관련", "오늘", "이번",
        "최근", "기자", "사진", "뉴스", "보도", "지난", "올해", "내년", "지난해", "오전",
        "오후", "이날", "통해", "위해", "대해", "따라", "대한", "경우", "때문", "함께",
        "현재", "당시", "이후", "이상", "가운데", "밝혔다", "말했다", "전했다",
    }
    particles = sorted(
        ("으로부터", "에게서", "에서는", "으로는", "이라며", "이라고", "에서의", "까지는",
         "부터는", "으로", "에서", "에게", "처럼", "보다", "까지", "부터", "하고", "이며",
         "이라", "은", "는", "이", "가", "을", "를", "에", "의", "와", "과", "도", "로", "만"),
        key=len, reverse=True,
    )
    text = " ".join(
        article.get("title", "") + " " + article.get("description", "")
        for article in articles
    )
    counts = Counter()
    for token in re.findall(r"[가-힣]{2,}|[A-Za-z]{3,}|[0-9]{2,}", text):
        word = token.lower()
        for suffix in particles:
            if len(word) > len(suffix) + 1 and word.endswith(suffix):
                word = word[:-len(suffix)]
                break
        if word not in stopwords and word != query and len(word) >= 2:
            counts[word] += 1
    return counts


def _region_wordcloud_mask(region, width=1000, height=480):
    names = {"서울": "서울특별시", "제주": "제주특별자치도"}
    data = json.loads((DATA_DIR / "seoul_jeju_boundaries.geojson").read_text(encoding="utf-8"))
    feature = next(item for item in data["features"] if item["properties"]["name"] == names[region])
    geometry = feature["geometry"]
    polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    if region == "제주" and polygons:
        def polygon_area(polygon):
            ring = polygon[0]
            return abs(sum(
                ring[i][0] * ring[(i + 1) % len(ring)][1]
                - ring[(i + 1) % len(ring)][0] * ring[i][1]
                for i in range(len(ring))
            ))
        polygons = [max(polygons, key=polygon_area)]

    positions = [point for polygon in polygons for ring in polygon for point in ring]
    lons, lats = [p[0] for p in positions], [p[1] for p in positions]
    lon_scale = math.cos(math.radians(sum(lats) / len(lats)))
    min_x, max_x = min(x * lon_scale for x in lons), max(x * lon_scale for x in lons)
    min_y, max_y = min(lats), max(lats)
    pad = 28
    scale = min((width - 2 * pad) / max(max_x - min_x, 1e-9),
                (height - 2 * pad) / max(max_y - min_y, 1e-9))
    off_x = (width - (max_x - min_x) * scale) / 2
    off_y = (height - (max_y - min_y) * scale) / 2

    def project(ring):
        return [
            (round(off_x + (lon * lon_scale - min_x) * scale),
             round(height - off_y - (lat - min_y) * scale))
            for lon, lat in ring
        ]

    mask_image = Image.new("L", (width, height), 255)
    draw = ImageDraw.Draw(mask_image)
    for polygon in polygons:
        for ring_index, ring in enumerate(polygon):
            points = project(ring)
            if len(points) >= 3:
                draw.polygon(points, fill=0 if ring_index == 0 else 255)
    return np.asarray(mask_image)


def draw_keyword_cloud(counts, region, colormap="Set2"):
    font_path = FONT_DIR / "GowunDodum-Regular.ttf"
    if not font_path.exists():
        font_path = FONT_DIR / "malgun.ttf"
    if not font_path.exists():
        font_path = Path("C:/Windows/Fonts/malgun.ttf")
    if not counts or not font_path.exists():
        return None
    width, height = 1000, 480
    mask = _region_wordcloud_mask(region, width, height)
    cloud = WordCloud(
        width=width, height=height, font_path=str(font_path),
        background_color=None, mode="RGBA", mask=mask,
        colormap=colormap, max_words=90, collocations=False,
        prefer_horizontal=0.9, random_state=23,
    ).generate_from_frequencies(counts)
    image = cloud.to_image().convert("RGBA")
    fig, ax = plt.subplots(figsize=(10, 4.8))
    fig.patch.set_alpha(0)
    ax.imshow(image, interpolation="bilinear")
    ax.axis("off")
    fig.tight_layout(pad=0)
    return fig


def render_public_perception():
    st.title("사람들의 인식")

    loading_slot = st.empty()
    _show_loading_message(loading_slot)
    seoul_result = crawl_naver_news("서울")
    jeju_result = crawl_naver_news("제주")
    loading_slot.empty()

    cloud_columns = st.columns(2, gap="medium")
    for column, query, result, colormap in zip(
        cloud_columns,
        ("서울", "제주"),
        (seoul_result, jeju_result),
        ("Blues", "Oranges"),
    ):
        with column:
            st.subheader(f"‘{query}’ 네이버 뉴스 키워드")
            articles = result.get("articles", [])
            if not articles:
                st.info(result.get("error") or "분석할 뉴스 검색 결과가 없습니다.")
            else:
                counts = keyword_frequencies(articles, query)
                cloud_fig = draw_keyword_cloud(counts, region=query, colormap=colormap)
                if cloud_fig is None:
                    st.info("분석할 단어가 부족하거나 한글 폰트를 찾지 못해 워드클라우드를 만들지 못했습니다.")
                else:
                    st.pyplot(cloud_fig, clear_figure=True)
                    plt.close(cloud_fig)
                st.caption(f"총 {len(articles)}건, 제목 및 요약")
                if result.get("error"):
                    st.caption(result["error"])

            st.markdown(f"#### 최근 ‘{query}’ 뉴스")
            if articles:
                for index, article in enumerate(articles[:7], start=1):
                    safe_title = html.escape(article["title"])
                    safe_url = html.escape(article["url"], quote=True)
                    st.markdown(
                        f'{index}. <a href="{safe_url}" target="_blank" '
                        f'rel="noopener">{safe_title}</a>',
                        unsafe_allow_html=True,
                    )

    st.subheader("'가보고 싶은 지역' 관심도 비교")
    interest_path = DATA_DIR / "travel_destination_interest_2025.csv"
    with interest_path.open("r", encoding="utf-8-sig", newline="") as f:
        interest_rows = list(csv.DictReader(f))
    interest_regions = [row["지역"] for row in interest_rows]
    interest_values = [float(row["관심도(%)"]) for row in interest_rows]
    interest_fig = px.bar(
        x=interest_regions,
        y=interest_values,
        text=[f"{value:.1f}%" for value in interest_values],
        color=["제주도", "서울특별시"],
        color_discrete_map={"제주도": "#E8893A", "서울특별시": "#2F6BBD"},
        labels={"x": "지역", "y": "관심도 (%)", "color": "지역"},
    )
    interest_fig.update_traces(textposition="outside", cliponaxis=False)
    interest_fig.update_layout(
        showlegend=False,
        xaxis_title=None,
        yaxis_title="관심도 (%)",
        yaxis_range=[0, 40],
        margin=dict(t=20, b=10),
    )
    st.plotly_chart(interest_fig, width="stretch")
    st.caption(
        "출처: 컨슈머인사이트. (2025). 월간 국내·해외 여행 동향 보고서: 2025년 5월. 「국내 여행지 관심도(가보고 싶다는 생각)」"
    )

def render_seoul_density_map():
    density_path = DATA_DIR / "seoul_gu_population_density_2024Q2.geojson"
    data = json.loads(density_path.read_text(encoding="utf-8"))
    colors = {
        1: "#DBEAFE",
        2: "#93C5FD",
        3: "#60A5FA",
        4: "#2F6BBD",
        5: "#1E3A8A",
    }
    labels = {
        int(feature["properties"]["density_class"]): feature["properties"]["density_class_label"]
        for feature in data["features"]
    }

    map_view = folium.Map(
        location=[37.5665, 126.9780],
        zoom_start=10,
        tiles="OpenStreetMap",
        control_scale=True,
        width="100%",
        height=520,
    )
    boundary_layer = folium.GeoJson(
        data,
        name="2024년 2분기 자치구별 인구밀도",
        style_function=lambda feature: {
            "fillColor": feature["properties"]["fill_color"],
            "color": "#ffffff",
            "weight": 1.4,
            "fillOpacity": 0.86,
        },
        highlight_function=lambda feature: {
            "color": "#111827",
            "weight": 2.5,
            "fillOpacity": 0.95,
        },
        tooltip=folium.GeoJsonTooltip(
            fields=[
                "SIG_KOR_NM",
                "population_display",
                "area_display",
                "density_display",
                "density_step_display",
            ],
            aliases=["자치구", "인구", "면적", "인구밀도", "5단계 구간"],
            sticky=True,
            labels=True,
        ),
    ).add_to(map_view)
    map_view.fit_bounds(boundary_layer.get_bounds(), padding=(12, 12))

    legend_rows = "".join(
        f'<div style="display:flex;align-items:center;margin:4px 0;">'
        f'<span style="display:inline-block;width:17px;height:17px;background:{colors[level]};'
        f'border:1px solid #64748b;margin-right:7px;"></span>'
        f'<span>{level}단계&nbsp; {labels[level]}</span></div>'
        for level in range(1, 6)
    )
    legend = folium.Element(
        '<div style="position:fixed;bottom:24px;left:24px;z-index:9999;'
        'background:rgba(255,255,255,.95);padding:10px 13px;border:1px solid #64748b;'
        'border-radius:5px;font-size:12px;color:#111827;box-shadow:0 1px 4px #64748b;">'
        '<strong>인구밀도 (명/㎢)</strong>' + legend_rows + '</div>'
    )
    map_view.get_root().html.add_child(legend)
    folium.LayerControl(collapsed=True).add_to(map_view)
    components.html(map_view.get_root().render(), height=545, scrolling=False)


def render_jeju_density_map():
    density_path = DATA_DIR / "jeju_eup_myeon_dong_population_density_2024Q2.geojson"
    data = json.loads(density_path.read_text(encoding="utf-8"))
    colors = {
        1: "#FFF1E2",
        2: "#FADBB9",
        3: "#F4BF89",
        4: "#EEA15A",
        5: "#E8893A",
    }
    features = data["features"]
    for feature in features:
        props = feature["properties"]
        props["fill_color"] = colors[int(props["density_step"])]
        props["population_display"] = f"{props['population_avg']:,}명"
        props["area_display"] = f"{props['area_km2']:,.2f}㎢"
        props["density_display"] = f"{props['density']:,.1f}명/㎢"
        props["density_step_display"] = f"{props['density_step']}단계"
    grouped = {
        level: sorted(f["properties"]["density"] for f in features
                      if f["properties"]["density_step"] == level)
        for level in range(1, 6)
    }
    labels = {
        level: f"{values[0]:,.0f}–{values[-1]:,.0f}"
        for level, values in grouped.items()
    }

    map_view = folium.Map(
        location=[33.38, 126.55],
        zoom_start=9,
        tiles="OpenStreetMap",
        control_scale=True,
        width="100%",
        height=520,
    )
    boundary_layer = folium.GeoJson(
        data,
        name="2024년 2분기 읍·면·동별 인구밀도",
        style_function=lambda feature: {
            "fillColor": feature["properties"]["fill_color"],
            "color": "#ffffff",
            "weight": 1.15,
            "fillOpacity": 0.86,
        },
        highlight_function=lambda feature: {
            "color": "#111827",
            "weight": 2.5,
            "fillOpacity": 0.96,
        },
        tooltip=folium.GeoJsonTooltip(
            fields=["area_name", "population_display", "area_display", "density_display", "density_step_display"],
            aliases=["행정구역", "2분기 평균 인구", "면적", "인구밀도", "5분위 구간"],
            sticky=True,
            labels=True,
        ),
    ).add_to(map_view)
    map_view.fit_bounds(boundary_layer.get_bounds(), padding=(18, 18))

    legend_rows = "".join(
        f'<div style="display:flex;align-items:center;margin:4px 0;">'
        f'<span style="display:inline-block;width:17px;height:17px;background:{colors[level]};'
        f'border:1px solid #64748b;margin-right:7px;"></span>'
        f'<span>{level}단계&nbsp; {labels[level]}명/㎢</span></div>'
        for level in range(1, 6)
    )
    legend = folium.Element(
        '<div style="position:fixed;bottom:24px;left:24px;z-index:9999;'
        'background:rgba(255,255,255,.96);padding:10px 13px;border:1px solid #64748b;'
        'border-radius:5px;font-size:12px;color:#111827;box-shadow:0 1px 4px #64748b;">'
        '<strong>인구밀도 (명/㎢)</strong>' + legend_rows + '</div>'
    )
    map_view.get_root().html.add_child(legend)
    folium.LayerControl(collapsed=True).add_to(map_view)
    components.html(map_view.get_root().render(), height=545, scrolling=False)

def _terrain_tooltip_html(item, image_width=300):
    """Show verified photos only; omit the image section when no exact photo is available."""
    title = html.escape(item["name"])
    admin = html.escape(item["admin"])
    description = html.escape(item["description"])
    photo_html = ""
    if item.get("image") and item.get("photo_source"):
        photo_source = html.escape(item["photo_source"], quote=True)
        image_url = html.escape(item["image"], quote=True)
        credit = html.escape(item.get("credit", "사진 출처"))
        photo_html = (
            f'<div style="margin-top:7px"><img src="{image_url}" alt="{title} 경관 사진" '
            f'style="display:block;width:100%;max-height:100px;object-fit:cover;border-radius:5px" '
            f'onerror="this.style.display=\'none\'">'
            f'<a href="{photo_source}" target="_blank" rel="noopener" '
            f'style="font-size:11px;color:#526174">사진 출처: {credit}</a></div>'
        )
    else:
        photo_html = '<div style="margin-top:6px;color:#526174;font-size:12px">확인된 해당 지점 사진 자료가 없어 설명만 표시합니다.</div>'
    return (
        '<div style="width:230px;white-space:normal;font-family:Arial,sans-serif;'
        'color:#172033;line-height:1.45">'
        f'<b style="font-size:15px">{title}</b><br>'
        f'<span style="color:#536174">행정구역: {admin}</span><br>'
        f'<span>{description}</span>{photo_html}</div>'
    )


def _add_named_marker(map_view, item, color):
    label = html.escape(item["name"])
    # Keep the clickable hit area to the dot and its own label. Larger invisible
    # DivIcons used to overlap and could open a neighboring river's tooltip.
    label_offsets = {
        "북한산": (-72, -23), "도봉산": (12, -23),
        "새별오름": (-78, -23), "다랑쉬오름": (-88, -24), "용눈이오름": (12, 12),
        "거문오름": (-82, -24), "성산일출봉": (-96, -23),
        "한천": (-70, -23), "산지천": (12, 12),
        "외도천": (-76, -23), "월대천": (12, 12),
        "강정천": (-80, -23), "효돈천": (14, 12),
    }
    offset_x, offset_y = label_offsets.get(item["name"], (12, -13))
    marker_icon = folium.DivIcon(
        icon_size=(1, 1),
        icon_anchor=(0, 0),
        html=(
            '<div style="position:relative;width:1px;height:1px;overflow:visible">'
            f'<span style="position:absolute;left:-6px;top:-6px;width:12px;height:12px;'
            f'box-sizing:border-box;border:2px solid white;border-radius:50%;background:{color};'
            'box-shadow:0 1px 4px #334155;cursor:pointer"></span>'
            f'<span style="position:absolute;left:{offset_x}px;top:{offset_y}px;'
            'padding:2px 4px;border-radius:4px;background:rgba(255,255,255,.95);'
            f'border:1px solid {color};color:#172033;font-size:11px;font-weight:700;'
            f'white-space:nowrap;box-shadow:0 1px 3px #64748b;cursor:pointer">{label}</span></div>'
        ),
    )
    folium.Marker(
        [item["lat"], item["lon"]],
        icon=marker_icon,
        tooltip=folium.Tooltip(_terrain_tooltip_html(item), sticky=True, direction="top"),
        z_index_offset=1000,
    ).add_to(map_view)


def _add_admin_boundaries(map_view, geojson_name, region_color):
    boundary_path = DATA_DIR / geojson_name
    if not boundary_path.exists():
        st.warning(f"행정구역 경계 파일을 찾지 못했습니다: {boundary_path.name}")
        return None
    with boundary_path.open("r", encoding="utf-8") as boundary_file:
        boundary_data = json.load(boundary_file)
    folium.GeoJson(
        boundary_data,
        name="행정구역 경계",
        style_function=lambda _feature: {
            "color": region_color, "weight": 1.0, "opacity": 0.68,
            "fillColor": region_color, "fillOpacity": 0.20,
        },
        highlight_function=lambda _feature: {
            "color": region_color, "weight": 2, "fillOpacity": 0.32,
        },
        tooltip=folium.GeoJsonTooltip(
            fields=["name"], aliases=["행정구역"], sticky=True
        ),
    ).add_to(map_view)
    return boundary_data


def _add_region_boundary(map_view, region_name):
    """Add only the selected Seoul/Jeju si-do outline with a light gray fill."""
    boundary_path = DATA_DIR / "seoul_jeju_boundaries.geojson"
    if not boundary_path.exists():
        st.warning(f"시·도 경계 파일을 찾지 못했습니다: {boundary_path.name}")
        return
    with boundary_path.open("r", encoding="utf-8") as boundary_file:
        regions = json.load(boundary_file)
    selected = [
        feature for feature in regions.get("features", [])
        if feature.get("properties", {}).get("name") == region_name
    ]
    if not selected:
        st.warning(f"{region_name} 시·도 경계를 찾지 못했습니다.")
        return
    region_data = {"type": "FeatureCollection", "features": selected}
    folium.GeoJson(
        region_data,
        name=f"{region_name} 경계",
        style_function=lambda _feature: {
            "color": "#2F6BBD" if region_name == "서울특별시" else "#E8893A",
            "weight": 1.6, "opacity": 0.72,
            "fillColor": "#2F6BBD" if region_name == "서울특별시" else "#E8893A",
            "fillOpacity": 0.20,
        },
        tooltip=folium.GeoJsonTooltip(fields=["name"], aliases=["시·도"]),
    ).add_to(map_view)
    return region_data


def _render_folium_map(map_view, height=500):
    folium.LayerControl(collapsed=True).add_to(map_view)
    components.html(map_view.get_root().render(), height=height, scrolling=False)


MOUNTAIN_POIS = {
    "seoul": [
        {"name":"북한산", "admin":"서울특별시 은평구·강북구·종로구 일대", "lat":37.6585,"lon":126.9770,
         "description":"서울 북쪽의 화강암 봉우리와 능선, 도심 조망으로 잘 알려진 산입니다.",
         "image":"https://mediahub.seoul.go.kr/uploads/mediahub/2024/10/tOieMXHBIktKZzBhNVzBJUIMprlAmGac.jpg", "photo_source":"https://mediahub.seoul.go.kr/archives/2012455", "credit":"서울시 미디어허브"},
        {"name":"도봉산", "admin":"서울특별시 도봉구 도봉동 일대", "lat":37.6990,"lon":127.0150,
         "description":"도봉산의 바위 봉우리와 서울둘레길 북동부 산악 경관을 대표하는 산입니다."},
        {"name":"인왕산", "admin":"서울특별시 종로구·서대문구 경계", "lat":37.5840,"lon":126.9580,
         "description":"성곽길과 바위 능선, 서울 도심을 함께 조망할 수 있는 산입니다.",
         "image":"https://www.seoulpost.co.kr/paper/data/news/images/2012/08/1_L_1345989295_9.JPG", "photo_source":"https://www.seoulpost.co.kr/news/20898", "credit":"서울포스트"},
        {"name":"남산", "admin":"서울특별시 중구·용산구 경계", "lat":37.5512,"lon":126.9882,
         "description":"서울 도심 한가운데 솟아 서울타워와 도심 스카이라인을 함께 보여주는 산입니다.",
         "image":"https://worldradiomap.com/kr/seoul_img/namsan_04.jpg", "photo_source":"https://worldradiomap.com/kr/seoul", "credit":"World Radio Map (남산 경관 예시)"},
        {"name":"관악산", "admin":"서울특별시 관악구·금천구 경계 산자락", "lat":37.4450,"lon":126.9640,
         "description":"서울 남쪽 경계를 이루는 산악 지형으로 암릉과 능선 조망이 특징입니다.",
         "image":"https://www.heritage.go.kr/unisearch/images/nature_heri/thumb/0000000001645964.jpg", "photo_source":"https://www.heritage.go.kr/", "credit":"국가유산포털 (연주대 경관)"},
        {"name":"아차산", "admin":"서울특별시 광진구·경기도 구리시 경계", "lat":37.5545,"lon":127.1030,
         "description":"한강과 서울 동부 시가지를 바라보는 낮은 산지 경관으로 유명합니다.",
         "image":"https://data.si.re.kr/photos/files/img/06/06F02211Aa32000.jpg", "photo_source":"https://data.si.re.kr/photo/06f02211aa32000", "credit":"서울연구데이터서비스"},
        {"name":"수락산", "admin":"서울특별시 노원구 상계동·경기도 경계", "lat":37.6700,"lon":127.0810,
         "description":"서울 동북부의 바위 능선과 도시 가장자리 풍경을 보여주는 산입니다.",
         "image":"https://data.si.re.kr/photos/files/img/06/06I03504Aa12000.jpg", "photo_source":"https://data.si.re.kr/photo/06I03504Aa12000", "credit":"서울연구데이터서비스"},
    ],
    "jeju": [
        {"name":"한라산", "admin":"제주시·서귀포시 경계, 한라산국립공원", "lat":33.3617,"lon":126.5292,
         "description":"제주 중앙부의 순상화산이며 백록담과 고산 식생 경관을 대표합니다.",
         "image":"https://cdn.eroun.net/news/photo/201906/6251_22336_390.jpg", "photo_source":"https://www.eroun.net/news/articleView.html?idxno=6251", "credit":"이로운넷 (백록담 경관)"},
        {"name":"새별오름", "admin":"제주시 애월읍 봉성리", "lat":33.3667,"lon":126.3571,
         "description":"완만한 초지 사면과 억새, 정상에서 바라보는 제주 서부 들판이 특징입니다.",
         "image":"https://www.channeljeju.com/news/photo/202305/88175_91001_4717.jpg", "photo_source":"https://www.channeljeju.com/news/articleView.html?idxno=88175", "credit":"채널제주"},
        {"name":"다랑쉬오름", "admin":"제주시 구좌읍 세화리", "lat":33.4750,"lon":126.8270,
         "description":"뚜렷한 원형 분화구와 동부 오름 군락을 조망할 수 있는 대표 오름입니다.",
         "image":"https://cdnweb01.wikitree.co.kr/webdata/editor/202604/09/img_20260409153629_a833c310.webp", "photo_source":"https://www.wikitree.co.kr/articles/1130618", "credit":"위키트리"},
        {"name":"거문오름", "admin":"제주시 조천읍 선흘리", "lat":33.4560,"lon":126.7120,
         "description":"용암동굴계와 숲길이 이어지는 UNESCO 세계자연유산 지형입니다.",
         "image":"https://api.cdn.visitjeju.net/photomng/imgpath/201804/30/e05943ea-8718-4891-bfdb-22ebf6008788.webp", "photo_source":"https://www.visitjeju.net/en/detail/view?contentsid=CONT_000000000500034", "credit":"제주관광공사 VISITJEJU"},
        {"name":"성산일출봉", "admin":"서귀포시 성산읍 성산리", "lat":33.4580,"lon":126.9420,
         "description":"바다에서 솟은 응회구와 분화구 능선이 어우러진 해안 화산 경관입니다."},
        {"name":"산방산", "admin":"서귀포시 안덕면 사계리", "lat":33.2410,"lon":126.3120,
         "description":"해안 평야 위에 솟은 종상화산으로 용머리해안과 함께 서남부 경관을 이룹니다.",
         "image":"https://api.cdn.visitjeju.net/photomng/imgpath/202410/16/42bf5c8d-5f12-4870-8c1d-7a021852a425.webp", "photo_source":"https://m.visitjeju.net/kr/detail/view?contentsid=CONT_000000000500285", "credit":"제주관광공사 VISITJEJU"},
        {"name":"용눈이오름", "admin":"제주시 구좌읍 종달리", "lat":33.4590,"lon":126.8320,
         "description":"부드러운 능선과 분화구가 이어지는 제주 동부의 대표적인 오름입니다."},
    ],
}

RIVER_POIS = {
    "seoul": [
        {"name":"한강", "admin":"서울특별시 한강 본류", "lat":37.5280,"lon":126.9650,
         "description":"서울을 동서로 가로지르는 본류와 넓은 둔치·교량 경관입니다.",
         "image":"https://pacer-note-images.pacer.cc/203837221_83EC3354-8E4A-48BC-B6A7-11673E6FF3CB_1567727887.jpg", "photo_source":"https://www.mypacer.com/de/routes/86227/han-fluss-wanderung-weg-yangcheon-gu-seoul-s%C3%BCdkorea", "credit":"Pacer 이용자 사진"},
        {"name":"중랑천", "admin":"성동구·동대문구·중랑구·노원구 일대", "lat":37.5760,"lon":127.0730,
         "description":"서울 동북부를 남쪽으로 흐르며 한강에 합류하는 대표 지류입니다.",
         "image":"https://data.si.re.kr/sites/default/files/photos6/06K02805Bb80000.jpg", "photo_source":"https://data.si.re.kr/photo/06K02805Bb80000", "credit":"서울연구데이터서비스"},
        {"name":"안양천", "admin":"강서구·양천구·영등포구·구로구·금천구 일대", "lat":37.5180,"lon":126.8700,
         "description":"서울 서남부를 지나 한강으로 합류하는 하천과 산책로 경관입니다.",
         "image":"https://img.seoul.co.kr/img/upload/2022/06/08/SSI_20220608155623_O2.jpg", "photo_source":"https://www.seoul.co.kr/news/life/2022/06/08/20220608500145", "credit":"서울신문 (안양천 경관)"},
        {"name":"탄천", "admin":"강남구·송파구 일대", "lat":37.5140,"lon":127.1030,
         "description":"서울 동남부에서 한강에 합류하는 지류로 하천변 녹지와 보행로가 이어집니다."},
        {"name":"홍제천", "admin":"서대문구·마포구 일대", "lat":37.5790,"lon":126.9300,
         "description":"북한산 자락에서 도심을 지나 홍연교 부근으로 이어지는 하천입니다."},
        {"name":"청계천", "admin":"종로구·중구 일대", "lat":37.5690,"lon":126.9900,
         "description":"복원된 도심 하천으로 보행로와 도심 경관이 나란히 이어집니다.",
         "image":"https://upload.wikimedia.org/wikipedia/commons/5/56/Cheonggyecheon%28river%29.jpg", "photo_source":"https://commons.wikimedia.org/wiki/File:Cheonggyecheon(river).jpg", "credit":"Wikimedia Commons"},
        {"name":"불광천", "admin":"은평구·서대문구·마포구 일대", "lat":37.6130,"lon":126.9100,
         "description":"서울 서북부 주거지를 통과해 한강으로 향하는 지류입니다."},
    ],
    "jeju": [
        {"name":"한천", "admin":"제주시 용담동·오라동 일대", "lat":33.4980,"lon":126.5160,
         "description":"제주시 도심을 지나는 하천으로, 현무암 하상과 깊게 파인 하곡이 드러납니다.",
         "image":"https://cdn.imweb.me/thumbnail/20220804/b830fba2d0c7a.png", "photo_source":"https://ecoview.or.kr/ecology/?bmode=view&idx=12513728", "credit":"에코뷰 (한천 경관)"},
        {"name":"산지천", "admin":"제주시 건입동·일도1동", "lat":33.5140,"lon":126.5280,
         "description":"제주 원도심을 흐르는 친수 공간으로 정비된 산책로와 하천 경관이 특징입니다.",
         "image":"https://cdn.welfarehello.com/naver-blog/production/wowjejusi/2024-02/223351909006/wowjejusi_223351909006_0.jpg", "photo_source":"https://www.welfarehello.com/community/hometownNews/a34ebae8-c55e-4a7f-9db3-6d2495538a18", "credit":"제주시 소개 사진 (산지천)"},
        {"name":"외도천", "admin":"제주시 외도동", "lat":33.4930,"lon":126.4400,
         "description":"제주 북서부 하천 지형의 사례입니다. 평상시 유량은 구간과 계절에 따라 달라집니다."},
        {"name":"월대천", "admin":"제주시 외도동", "lat":33.5000,"lon":126.4340,
         "description":"바닷가 가까이에서 용천수의 영향을 받는 구간이 있어 물이 흐르는 경관도 나타납니다."},
        {"name":"천미천", "admin":"제주시 구좌읍·표선면 일대", "lat":33.4100,"lon":126.7800,
         "description":"제주 동부를 길게 연결하는 하천입니다. 비가 내릴 때 유량이 커지는 계절성이 큽니다.",
         "image":"https://blog.kakaocdn.net/dna/AU9iv/btseqtg2tC3/AAAAAAAAAAAAAAAAAAAAANbQZbc7Vmis2W2XOzdhl-FawzP_I_ESxXB0aFW53reB/img.jpg?allow_ip=&allow_referer=&credential=yqXZFxpELC7KVnFOS48ylbz2pIh7yKj8&expires=1772290799&signature=skI6AdeV%2BYDzxNWLtUxBJ6wuIKA%3D", "photo_source":"https://invitetour.tistory.com/2375", "credit":"천미천 경관 사진"},
        {"name":"효돈천", "admin":"서귀포시 하효동·남원읍 하례리", "lat":33.2480,"lon":126.6200,
         "description":"한라산 남사면에서 서귀포 해안으로 이어지는 계곡 하천입니다."},
        {"name":"강정천", "admin":"서귀포시 강정동", "lat":33.2480,"lon":126.4800,
         "description":"용천수의 영향을 받아 물이 흐르는 구간이 있는 서귀포 하천입니다.",
         "image":"https://api.cdn.visitjeju.net/photomng/imgpath/201804/30/c646ce89-bcb8-410b-8828-0dcf1bf5bf32.webp", "photo_source":"https://visitjeju.net/my/detail/view?contentsid=CONT_000000000500024", "credit":"제주관광공사 VISITJEJU (강정천)"},
    ],
}

def _geojson_lonlat_pairs(value):
    """Yield (longitude, latitude) pairs from GeoJSON structures."""
    if isinstance(value, dict):
        if "coordinates" in value:
            yield from _geojson_lonlat_pairs(value["coordinates"])
        elif "geometry" in value:
            yield from _geojson_lonlat_pairs(value["geometry"])
        elif "features" in value:
            yield from _geojson_lonlat_pairs(value["features"])
        else:
            for child in value.values():
                yield from _geojson_lonlat_pairs(child)
    elif isinstance(value, (list, tuple)):
        if len(value) >= 2 and isinstance(value[0], (int, float)) and isinstance(value[1], (int, float)):
            yield float(value[0]), float(value[1])
        else:
            for child in value:
                yield from _geojson_lonlat_pairs(child)


def _fit_map_to_contents(map_view, boundary_data, points, padding=28):
    """Fit the complete administrative outlines and marker positions into a Folium map."""
    bounds_points = list(_geojson_lonlat_pairs(boundary_data or {}))
    bounds_points.extend((float(point["lon"]), float(point["lat"])) for point in points)
    if not bounds_points:
        return
    longitudes = [point[0] for point in bounds_points]
    latitudes = [point[1] for point in bounds_points]
    map_view.fit_bounds(
        [[min(latitudes), min(longitudes)], [max(latitudes), max(longitudes)]],
        padding_top_left=[padding, padding],
        padding_bottom_right=[padding, padding],
    )


def _make_feature_map(region):
    if region == "seoul":
        return folium.Map(location=[37.5665, 126.9780], zoom_start=10, tiles="OpenStreetMap", control_scale=True)
    return folium.Map(location=[33.38, 126.55], zoom_start=9, tiles="OpenStreetMap", control_scale=True)


def render_terrain():
    st.subheader("지형도 비교")
    terrain_cols = st.columns(2, gap="medium")
    terrain_maps = [
        ("서울", IMAGE_DIR / "terrain_seoul_30m.png"),
        ("제주", IMAGE_DIR / "terrain_jeju_30m.png"),
    ]
    for col, (region, image_path) in zip(terrain_cols, terrain_maps):
        with col:
            st.markdown(f"#### {region}")
            if image_path.exists():
                st.image(str(image_path), width="stretch")
            else:
                st.warning(f"{region} 지형도 파일을 찾지 못했습니다: {image_path.name}")
    st.info("서울은 시 외곽 지역에 해발고도가 높은 산들이 주로 위치한다. 제주는 중심에 한라산이 위치하고, 작은 오름들이 뽕뽕 솟아나있는 모습을 볼 수 있다.")
    st.caption(
        "자료: AWS 공개 Terrain Tiles (SRTM 기반, 약 30m 해상도), 0–2,000m의 동일한 고도 색상 범위를 사용"
    )

    st.subheader("주요 산 및 오름 위치")
    mountain_cols = st.columns(2, gap="medium")
    for col, region_key, label, color in [
        (mountain_cols[0], "seoul", "서울", "#2F6BBD"),
        (mountain_cols[1], "jeju", "제주", "#E8893A"),
    ]:
        with col:
            st.markdown(f"#### {label}")
            feature_map = _make_feature_map(region_key)
            boundaries = _add_region_boundary(
                feature_map,
                "서울특별시" if region_key == "seoul" else "제주특별자치도",
            )
            for poi in MOUNTAIN_POIS[region_key]:
                _add_named_marker(feature_map, poi, color)
            _fit_map_to_contents(feature_map, boundaries, MOUNTAIN_POIS[region_key], padding=68)
            _render_folium_map(feature_map, height=500)
            st.caption("마커 또는 산 이름에 마우스를 올리면 행정구역과 경관 설명이 표시됩니다.")

    st.subheader("하천 지형 지도")
    river_cols = st.columns(2, gap="medium")
    for col, region_key, label, color in [
        (river_cols[0], "seoul", "서울", "#2F6BBD"),
        (river_cols[1], "jeju", "제주", "#E8893A"),
    ]:
        with col:
            st.markdown(f"#### {label}")
            feature_map = _make_feature_map(region_key)
            boundaries = _add_region_boundary(feature_map, "서울특별시" if region_key == "seoul" else "제주특별자치도")
            if region_key == "seoul":
                river_path = DATA_DIR / "seoul_rivers_2022.geojson"
                if river_path.exists():
                    with river_path.open("r", encoding="utf-8") as river_file:
                        river_data = json.load(river_file)
                    folium.GeoJson(
                        river_data,
                        name="하천 수역(2022 공간자료)",
                        style_function=lambda _feature: {
                            "color": "#39a9dc", "weight": 0.55,
                            "fillColor": "#75c9ed", "fillOpacity": 0.88,
                        },
                        tooltip=folium.GeoJsonTooltip(fields=["UCB"], aliases=["토지이용 코드"], sticky=True),
                    ).add_to(feature_map)
                else:
                    st.warning("서울 하천 공간자료가 없습니다. datas/seoul_rivers_2022.geojson을 확인하세요.")
            else:
                folium.raster_layers.WmsTileLayer(
                    url="https://ingis.jeju.go.kr/arcgis/services/JJGWIMS/JJGWIMS/MapServer/WMSServer",
                    layers="BML_RIVR_LS",
                    fmt="image/png",
                    transparent=True,
                    version="1.3.0",
                    name="제주도 공식 하천 공간정보",
                    overlay=True,
                    control=True,
                    show=True,
                ).add_to(feature_map)
            for poi in RIVER_POIS[region_key]:
                _add_named_marker(feature_map, poi, color)
            _fit_map_to_contents(feature_map, boundaries, RIVER_POIS[region_key], padding=42)
            _render_folium_map(feature_map, height=500)
            st.caption("마커에 마우스를 올리면 하천 이름, 행정구역, 설명을 볼 수 있습니다.")

def render_population_distribution():
    st.subheader("서울시와 제주도 인구 비교")
    total_population = {
        "지역": ["서울특별시", "제주특별자치도"],
        "인구수": [9_299_548, 664_792],
        "색상기준": ["서울", "제주"],
    }
    total_fig = px.bar(
        total_population,
        x="지역",
        y="인구수",
        color="색상기준",
        color_discrete_map={"서울": "#2F6BBD", "제주": "#E8893A"},
        text="인구수",
        labels={"인구수": "주민등록인구 (명)", "지역": "", "색상기준": "지역"},
    )
    total_fig.update_traces(texttemplate="%{text:,}명", textposition="outside", cliponaxis=False)
    total_fig.update_layout(
        showlegend=False,
        yaxis_title="주민등록인구 (명)",
        yaxis_tickformat=",",
        yaxis_rangemode="tozero",
        margin=dict(t=20, b=10),
    )
    st.plotly_chart(total_fig, width="stretch")
    st.caption("출처: 행정안전부 주민등록 인구통계, 2025년 12월 말 주민등록인구(외국인 제외)")

    st.subheader("1992~2025년 인구 변화 추세")
    trend_path = DATA_DIR / "population_trend_1992_2025.csv"
    with trend_path.open("r", encoding="utf-8-sig", newline="") as trend_file:
        trend_rows = list(csv.DictReader(trend_file))
    years = [int(row["year"]) for row in trend_rows]
    trend_specs = [
        ("서울특별시", "seoul_population", "#2F6BBD"),
        ("제주특별자치도", "jeju_population", "#E8893A"),
    ]
    trend_columns = st.columns(2, gap="medium")
    for column, (region_name, value_key, line_color) in zip(trend_columns, trend_specs):
        with column:
            st.markdown(f"**{region_name}**")
            trend_fig = go.Figure()
            population_values = [int(row[value_key]) for row in trend_rows]
            trend_fig.add_trace(go.Scatter(
                x=years,
                y=population_values,
                name=region_name,
                mode="lines+markers",
                line=dict(color=line_color, width=3),
                marker=dict(size=6),
                hovertemplate="%{x}년<br>%{y:,}명<extra></extra>",
            ))
            trend_fig.update_layout(
                xaxis_title="연도",
                yaxis_title="연말 주민등록인구 (명)",
                yaxis_tickformat=",",
                hovermode="x",
                margin=dict(l=15, r=15, t=15, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#111827"),
                xaxis=dict(showgrid=False, dtick=5),
                yaxis=dict(
                    range=[0, max(population_values) * 1.08],
                    rangemode="tozero",
                    gridcolor="rgba(17,24,39,0.12)",
                ),
            )
            st.plotly_chart(trend_fig, width="stretch")
    st.caption(
        "출처: 행정안전부 「주민등록인구현황」, KOSIS 통계표 DT_1B040A3. "
    )
    st.info("서울은 출산율 감소, 교외화에 따른 인구 유출 등으로 인해 인구가 지속적으로 줄어들고 있는 모습을 보였다. 제주도 또한 인구가 최근들어 감소하고 있다.")

    st.subheader("자치구·읍면동별 인구밀도 단계구분도")
    density_columns = st.columns(2, gap="medium")
    with density_columns[0]:
        st.markdown("### 서울 자치구")
        render_seoul_density_map()
        st.caption(
            "출처: 행정안전부 2024년 2분기 서울시 행정동 인구"
        )
    with density_columns[1]:
        st.markdown("### 제주 읍·면·동")
        render_jeju_density_map()
        st.caption(
            "출처: 행정안전부 2024년 4~6월 주민등록인구."
            "(4, 5, 6월 인구의 산술평균을 이용함.)" 
        )
    st.info("서울의 인구 분포에서는 도심에 인구가 적고 외곽 지역으로 인구가 분산된 도심 공동화 현상을 확인할 수 있었다. 반면 제주는 제주시와 서귀포시의 원도심 지역에 인구가 집중되어 있는 모습을 볼 수 있었다.")
    render_population_dotmap_animation()


def render_population_dotmap_animation():
    st.subheader("월별 인구 점묘도 애니메이션")
    st.write(
        "위에서 서울 또는 제주를 선택한 후 재생을 누르면 왼쪽 점묘도와 오른쪽 인구 상위 10개 레이스 애니메이션을 볼 수 있습니다!"
    )
    data_path = DATA_DIR / "population_dotmap_data.json"
    boundary_path = DATA_DIR / "population_dotmap_boundaries.geojson"
    template_path = APP_DIR / "source" / "population_dotmap_component.html"
    if not data_path.exists() or not boundary_path.exists() or not template_path.exists():
        st.warning("점묘도 자료가 없습니다. source/build_population_dotmap.py를 QGIS Python으로 실행해 주세요.")
        return
    try:
        data = json.loads(data_path.read_text(encoding="utf-8"))
        boundaries = json.loads(boundary_path.read_text(encoding="utf-8"))
        template = template_path.read_text(encoding="utf-8-sig")
    except (OSError, json.JSONDecodeError) as exc:
        st.error(f"점묘도 자료를 읽지 못했습니다: {exc}")
        return
    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\/")
    boundary_json = json.dumps(boundaries, ensure_ascii=False, separators=(",", ":")).replace("</", "<\/")
    emblem_dir = IMAGE_DIR / "seoul_gu_emblems"
    emblem_data = {}
    for asset in emblem_dir.glob("seoul-*-gu.*"):
        slug = asset.name.removeprefix("seoul-").removesuffix("-gu" + asset.suffix)
        mime = "image/svg+xml" if asset.suffix == ".svg" else ("image/jpeg" if asset.suffix in (".jpg", ".jpeg") else f"image/{asset.suffix[1:]}")
        emblem_data[slug] = f"data:{mime};base64," + base64.b64encode(asset.read_bytes()).decode("ascii")
    emblem_json = json.dumps(emblem_data, ensure_ascii=False, separators=(",", ":"))
    component_html = (template.replace("__DATA__", data_json).replace("__BOUNDARIES__", boundary_json)
                      .replace("__EMBLEMS__", emblem_json))
    components.html(component_html, height=760, scrolling=False)

def render_elevation_population_analysis():
    st.subheader("행정구역 평균 해발고도와 인구밀도 산점도 및 회귀분석")
    st.write("산이 있어서 해발고도가 높은 지역은 인구밀도가 낮게 나타날까? 행정구역별 평균 해발고도를 x축, 인구밀도를 y축으로 두고 회귀분석을 진행하였다.")
    data_path = DATA_DIR / "elevation_population_2024Q2.csv"
    if not data_path.exists():
        st.warning("분석 자료가 없습니다. source/elevation_population_analysis.py를 QGIS Python으로 실행해 주세요.")
        return
    with data_path.open("r", encoding="utf-8-sig", newline="") as data_file:
        rows = list(csv.DictReader(data_file))

    columns = st.columns(2, gap="medium")
    summaries = {}
    for column, region, color in zip(columns, ("서울", "제주"), ("#2F6BBD", "#E8893A")):
        region_rows = [row for row in rows if row["region"] == region]
        x = [float(row["mean_elevation_m"]) for row in region_rows]
        y = [float(row["density"]) for row in region_rows]
        n = len(x)
        x_mean = sum(x) / n
        y_mean = sum(y) / n
        sxx = sum((value - x_mean) ** 2 for value in x)
        syy = sum((value - y_mean) ** 2 for value in y)
        sxy = sum((xv - x_mean) * (yv - y_mean) for xv, yv in zip(x, y))
        slope = sxy / sxx if sxx else 0.0
        intercept = y_mean - slope * x_mean
        correlation = sxy / (sxx * syy) ** 0.5 if sxx and syy else 0.0
        r_squared = correlation ** 2
        df_num = 1
        df_den = n - 2
        f_statistic = (r_squared / (1.0 - r_squared)) * df_den if r_squared < 1.0 else float("inf")
        p_value = _f_test_p_value(f_statistic, df_num, df_den)
        summaries[region] = {
            "n": n, "slope": slope, "intercept": intercept,
            "r": correlation, "r_squared": r_squared,
            "f_statistic": f_statistic, "df_num": df_num, "df_den": df_den,
            "p_value": p_value,
        }

        with column:
            st.markdown(f"#### {region}")
            figure = go.Figure()
            figure.add_trace(go.Scatter(
                x=x,
                y=y,
                mode="markers",
                name="행정구역",
                marker=dict(color=color, size=8, opacity=0.72, line=dict(width=0.5, color="white")),
                customdata=[[row["name"], row["district"] or "제주특별자치도"] for row in region_rows],
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "행정구: %{customdata[1]}<br>"
                    "평균 해발고도: %{x:.1f} m<br>"
                    "인구밀도: %{y:,.0f}명/km²<extra></extra>"
                ),
            ))
            line_x = [min(x), max(x)]
            line_y = [slope * value + intercept for value in line_x]
            figure.add_trace(go.Scatter(
                x=line_x,
                y=line_y,
                mode="lines",
                name="단순선형회귀",
                line=dict(color=color, width=3, dash="dash"),
                hovertemplate="회귀선<br>평균 해발고도: %{x:.1f} m<br>예측 인구밀도: %{y:,.0f}명/km²<extra></extra>",
            ))
            figure.update_layout(
                xaxis_title="행정구역 평균 해발고도 (m)",
                yaxis_title="인구밀도 (명/km²)",
                hovermode="closest",
                legend=dict(orientation="h", y=1.03, x=0),
                margin=dict(l=20, r=15, t=20, b=20),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#30343f"),
                xaxis=dict(gridcolor="rgba(0,0,0,0.10)"),
                yaxis=dict(gridcolor="rgba(0,0,0,0.10)", rangemode="tozero", tickformat=","),
            )
            st.plotly_chart(figure, width="stretch", config={"displayModeBar": False})
            area_label = "행정동" if region == "서울" else "읍·면·동"
            st.caption(
                f"n={n}개 {area_label} · 회귀식: ŷ = {intercept:,.1f} {slope:+,.1f} × 고도(m) · "
                f"r={correlation:.2f} · R²={r_squared:.3f}"
            )

    seoul = summaries["서울"]
    jeju = summaries["제주"]
    if seoul["slope"] < 0 and jeju["slope"] < 0:
        st.info(
            f"두 지역 모두 고도가 높을수록 인구밀도가 낮아지는 음의 관계가 나타났다. 설명변수(평균 해발고도)가 반응변수(인구밀도)의 산포를 얼마나 잘 설명하는지를 나타내는 결정계수의 값이 서울(R²={seoul['r_squared']:.3f})보다 제주(R²={jeju['r_squared']:.3f})가 더 높게 나타나, 제주 지역의 인구밀도 산포를 평균 해발고도가 더 잘 설명하는 것으로 나타났으며, 서울의 경우에는 해발고도 외의 다른 요인이 인구 분포에 영향을 주는 것으로 보인다."
        )
        st.caption("F검정 결과, 서울과 제주 모두 유의수준 5%에서 단순회귀모형이 통계적으로 유의하게 나타남."
            f"F검정 상세: 서울 F({seoul['df_num']}, {seoul['df_den']})={seoul['f_statistic']:.2f}, "
            f"p={seoul['p_value']:.2e}; 제주 F({jeju['df_num']}, {jeju['df_den']})={jeju['f_statistic']:.2f}, "
            f"p={jeju['p_value']:.4f}."
        )
    st.caption(
        "자료 기준: 서울 2024년 2분기 행정동 - 426개 행정동, "
        "제주 2024년 4~6월 주민등록인구 평균 - 43개 읍·면·동 지역 / 평균 고도: 각 경계 안에 포함된 "
        "유효 SRTM 1 arc-second 격자(약 30m)의 산술평균"
    )


KMAForecastError = RuntimeError
KMA_BASE_URL = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0"
KST = timezone(timedelta(hours=9))
WEATHER_REGIONS = {
    "서울": {"nx": 60, "ny": 127, "color": "#2F6BBD", "grid_label": "서울시청 부근"},
    "제주": {"nx": 53, "ny": 38, "color": "#E8893A", "grid_label": "제주시청 부근"},
}
WEATHER_SITES = {
    "서울": [
        {"name": "서울시청", "button_label": "서울시청", "lat": 37.5665, "lon": 126.9780, "nx": 60, "ny": 127},
        {"name": "관악산", "button_label": "관악산", "lat": 37.4449, "lon": 126.9649, "nx": 60, "ny": 125},
    ],
    "제주": [
        {"name": "제주", "button_label": "제주", "lat": 33.4996, "lon": 126.5312, "nx": 53, "ny": 38},
        {"name": "성산", "button_label": "성산", "lat": 33.4588, "lon": 126.9425, "nx": 61, "ny": 38},
        {"name": "한림", "button_label": "한림", "lat": 33.4100, "lon": 126.2680, "nx": 48, "ny": 36},
        {"name": "서귀포", "button_label": "서귀포", "lat": 33.2539, "lon": 126.5597, "nx": 54, "ny": 33},
        {"name": "추자면", "button_label": "추자면", "lat": 33.9611, "lon": 126.2986, "nx": 49, "ny": 49},
    ],
}

def _weather_service_key():
    env_key = os.environ.get("DATA_GO_KR_SERVICE_KEY", "").strip()
    try:
        cloud_key = str(st.secrets.get("DATA_GO_KR_SERVICE_KEY", "")).strip()
    except Exception:
        cloud_key = ""
    return unquote((cloud_key or env_key).strip())


def _weather_error_code(error):
    return str(error).split(":", 1)[0]


@st.cache_data(ttl=600, show_spinner=False)
def _fetch_kma_page(service, base_date, base_time, nx, ny, page_no):
    key = _weather_service_key()
    if not key:
        raise KMAForecastError("NO_KEY")
    if service == "current":
        method = "getUltraSrtNcst"
    else:
        method = "getVilageFcst"
    params = {
        "serviceKey": key,
        "pageNo": page_no,
        "numOfRows": 1000,
        "dataType": "JSON",
        "base_date": base_date,
        "base_time": base_time,
        "nx": nx,
        "ny": ny,
    }
    try:
        response = requests.get(f"{KMA_BASE_URL}/{method}", params=params, timeout=15)
    except requests.RequestException as exc:
        raise KMAForecastError("NETWORK") from None
    if response.status_code != 200:
        raise KMAForecastError(f"HTTP_{response.status_code}")
    try:
        payload = response.json()
    except ValueError:
        raise KMAForecastError("BAD_RESPONSE") from None
    response_body = payload.get("response", {})
    header = response_body.get("header", {})
    result_code = str(header.get("resultCode", ""))
    if result_code not in ("00", "0000"):
        result_message = str(header.get("resultMsg", ""))
        raise KMAForecastError(f"{result_code}:{result_message}")
    body = response_body.get("body", {})
    total_count = int(body.get("totalCount", 0) or 0)
    raw_items = body.get("items", {}).get("item", []) or []
    if isinstance(raw_items, dict):
        raw_items = [raw_items]
    return raw_items, total_count


def _fetch_kma_feed(service, base_date, base_time, nx, ny):
    items, total_count = _fetch_kma_page(service, base_date, base_time, nx, ny, 1)
    if not items:
        raise KMAForecastError("NO_DATA")
    page_count = max(1, math.ceil(total_count / 1000))
    for page_no in range(2, page_count + 1):
        page_items, _ = _fetch_kma_page(service, base_date, base_time, nx, ny, page_no)
        items.extend(page_items)
    return items


def _latest_observation(now, nx, ny):
    safe_base = (now - timedelta(minutes=20)).replace(minute=0, second=0, microsecond=0)
    last_error = KMAForecastError("NO_DATA")
    for hours_back in range(4):
        base = safe_base - timedelta(hours=hours_back)
        date_text = base.strftime("%Y%m%d")
        time_text = base.strftime("%H00")
        try:
            items = _fetch_kma_feed("current", date_text, time_text, nx, ny)
            return {"items": items, "base_date": date_text, "base_time": time_text}
        except KMAForecastError as exc:
            last_error = exc
            if _weather_error_code(exc) not in ("NO_DATA", "03"):
                break
    raise last_error


def _forecast_issue_candidates(now):
    cutoff = now - timedelta(minutes=25)
    candidates = []
    issue_hours = (2, 5, 8, 11, 14, 17, 20, 23)
    for days_back in range(3):
        day = (now - timedelta(days=days_back)).date()
        for hour in issue_hours:
            candidate = datetime(day.year, day.month, day.day, hour, tzinfo=KST)
            if candidate <= cutoff:
                candidates.append(candidate)
    return sorted(candidates, reverse=True)


def _latest_short_forecast(now, nx, ny):
    last_error = KMAForecastError("NO_DATA")
    for base in _forecast_issue_candidates(now):
        date_text = base.strftime("%Y%m%d")
        time_text = base.strftime("%H00")
        try:
            items = _fetch_kma_feed("forecast", date_text, time_text, nx, ny)
            return {"items": items, "base_date": date_text, "base_time": time_text}
        except KMAForecastError as exc:
            last_error = exc
            if _weather_error_code(exc) not in ("NO_DATA", "03"):
                break
    raise last_error


def _is_missing_weather_value(value):
    if value is None or str(value).strip() == "":
        return True
    try:
        return float(value) <= -900
    except (TypeError, ValueError):
        return False


def _current_with_forecast_fallback(now, nx, ny):
    try:
        current = _latest_observation(now, nx, ny)
    except KMAForecastError:
        current = {"items": [], "base_date": "", "base_time": "", "source": "observation"}
    items = list(current.get("items", []))
    values = _items_by_category(items, "obsrValue")
    missing = {category for category in ("T1H", "RN1", "WSD", "VEC", "PTY", "REH") if _is_missing_weather_value(values.get(category))}
    if missing:
        try:
            forecast = _latest_short_forecast(now, nx, ny)
            rows = _forecast_groups(forecast["items"], now)
            if rows:
                valid_time, forecast_values = min(rows, key=lambda row: abs((row[0] - now).total_seconds()))
                category_map = {"T1H": "TMP", "RN1": "PCP", "WSD": "WSD", "VEC": "VEC", "PTY": "PTY"}
                for category in missing:
                    forecast_category = category_map.get(category)
                    value = forecast_values.get(forecast_category) if forecast_category else None
                    if value not in (None, ""):
                        items = [item for item in items if item.get("category") != category]
                        items.append({"category": category, "obsrValue": value})
                current.update({"source": "forecast_fallback", "valid_time": valid_time,
                                "base_date": forecast["base_date"], "base_time": forecast["base_time"]})
        except KMAForecastError:
            pass
    cleaned=[]
    for item in items:
        clean=dict(item)
        if _is_missing_weather_value(clean.get("obsrValue")):
            clean["obsrValue"]="자료 없음"
        cleaned.append(clean)
    current["items"]=cleaned
    current.setdefault("source", "observation")
    return current


def _items_by_category(items, value_field):
    return {item.get("category"): item.get(value_field) for item in items}


def _wind_direction(value):
    try:
        degrees = float(value) % 360
    except (TypeError, ValueError):
        return "자료 없음"
    directions = ("북", "북북동", "북동", "동북동", "동", "동남동", "남동", "남남동",
                  "남", "남남서", "남서", "서남서", "서", "서북서", "북서", "북북서")
    index = int((degrees + 11.25) // 22.5) % 16
    return f"{directions[index]}풍 ({degrees:.0f}°)"


def _precipitation_estimate(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if "강수없음" in text or text in ("0", "0.0", "0.0mm"):
        return 0.0
    numbers = [float(number) for number in re.findall(r"\d+(?:\.\d+)?", text)]
    if not numbers:
        return None
    if "미만" in text:
        return max(numbers[0] / 2, 0.1)
    if len(numbers) >= 2 and any(mark in text for mark in ("~", "∼", "-", "～")):
        return (numbers[0] + numbers[1]) / 2
    return numbers[0]


def _forecast_time(date_text, time_text):
    if time_text == "2400":
        day = datetime.strptime(date_text, "%Y%m%d") + timedelta(days=1)
        return day.replace(tzinfo=KST)
    return datetime.strptime(date_text + time_text, "%Y%m%d%H%M").replace(tzinfo=KST)


def _forecast_groups(items, now):
    grouped = {}
    for item in items:
        category = item.get("category")
        if category not in ("TMP", "PCP", "WSD", "VEC", "PTY", "POP"):
            continue
        try:
            timestamp = _forecast_time(item["fcstDate"], item["fcstTime"])
        except (KeyError, ValueError):
            continue
        if timestamp < now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=1):
            continue
        if timestamp > now + timedelta(hours=24):
            continue
        grouped.setdefault(timestamp, {})[category] = item.get("fcstValue")
    return sorted(grouped.items())


def _weather_figure(forecast_by_region, now, measure):
    fig = go.Figure()
    rain_heights = []
    for region in ("서울", "제주"):
        forecast = forecast_by_region.get(region)
        if not forecast:
            continue
        rows = _forecast_groups(forecast["items"], now)
        timestamps = [row[0] for row in rows]
        values = [row[1].get(measure) for row in rows]
        color = WEATHER_REGIONS[region]["color"]
        if measure == "TMP":
            numeric = [float(value) if value not in (None, "") else None for value in values]
            fig.add_trace(go.Scatter(
                x=timestamps, y=numeric, mode="lines+markers", name=region,
                line=dict(color=color, width=3), marker=dict(size=6),
                hovertemplate="%{x|%m/%d %H시}<br>기온: %{y:.1f}℃<extra>%{fullData.name}</extra>",
            ))
        elif measure == "PCP":
            heights = [_precipitation_estimate(value) for value in values]
            rain_heights.extend(height for height in heights if height is not None)
            fig.add_trace(go.Bar(
                x=timestamps, y=heights, name=region, marker_color=color,
                customdata=values,
                hovertemplate="%{x|%m/%d %H시}<br>예보 강수: %{customdata}<br>구간 대표값: %{y:.1f}mm<extra>%{fullData.name}</extra>",
            ))
            # Keep zero-rain hover targets without drawing circles over the bars.
            fig.add_trace(go.Scatter(
                x=timestamps, y=heights, mode="markers", showlegend=False,
                marker=dict(color=color, size=10, opacity=0), customdata=values,
                hovertemplate="%{x|%m/%d %H시}<br>예보 강수: %{customdata}<br>강수량: %{y:.1f}mm<extra>%{fullData.name}</extra>",
            ))
        else:
            numeric = [float(value) if value not in (None, "") else None for value in values]
            directions = [_wind_direction(row[1].get("VEC")) for row in rows]
            fig.add_trace(go.Scatter(
                x=timestamps, y=numeric, mode="lines+markers", name=region,
                line=dict(color=color, width=3), marker=dict(size=6), customdata=directions,
                hovertemplate="%{x|%m/%d %H시}<br>풍속: %{y:.1f}m/s<br>풍향: %{customdata}<extra>%{fullData.name}</extra>",
            ))
    if measure == "PCP":
        fig.update_layout(barmode="group")
        if rain_heights and not any(height > 0 for height in rain_heights):
            fig.add_annotation(text="예보 시간 중 강수 없음", x=0.5, y=0.58,
                               xref="paper", yref="paper", showarrow=False,
                               font=dict(size=15, color="#687386"), bgcolor="rgba(255,255,255,0.82)")
        elif not rain_heights:
            fig.add_annotation(text="강수 자료 없음", x=0.5, y=0.58,
                               xref="paper", yref="paper", showarrow=False,
                               font=dict(size=15, color="#687386"), bgcolor="rgba(255,255,255,0.82)")
    axis_titles = {"TMP": "기온 (℃)", "PCP": "시간별 예상 강수량 (mm)", "WSD": "풍속 (m/s)"}
    fig.update_layout(
        xaxis_title="예보 시각 (한국 표준시)",
        yaxis_title=axis_titles[measure],
        hovermode="x unified" if measure != "PCP" else "closest",
        legend=dict(orientation="h", y=1.03, x=0),
        margin=dict(l=20, r=15, t=15, b=20),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#30343f"),
        xaxis=dict(gridcolor="rgba(0,0,0,0.10)", tickformat="%m/%d<br>%H시", dtick=10800000),
        yaxis=dict(gridcolor="rgba(0,0,0,0.10)", rangemode="tozero"),
    )
    return fig


def _render_weather_map(region, current_by_site):
    sites=WEATHER_SITES[region]
    color=WEATHER_REGIONS[region]["color"]
    weather_map=folium.Map(location=[sites[0]["lat"],sites[0]["lon"]],
                           zoom_start=10 if region=="서울" else 8,
                           tiles="OpenStreetMap",control_scale=True,scrollWheelZoom=False)
    bounds=[]
    for site in sites:
        lat,lon=site["lat"],site["lon"]
        bounds.append([lat,lon])
        current=current_by_site.get(site["name"])
        if not current:
            folium.CircleMarker(location=[lat,lon],radius=5,color=color,fill=True,
                                fill_color=color,fill_opacity=0.75,
                                tooltip=f"{site['name']} · 날씨 자료 없음").add_to(weather_map)
            continue
        values=_items_by_category(current["items"],"obsrValue")
        temperature=values.get("T1H","자료 없음")
        rain=values.get("RN1","자료 없음")
        wind=values.get("WSD","자료 없음")
        direction=_wind_direction(values.get("VEC"))
        pty_labels={"0":"강수 없음","1":"비","2":"비/눈","3":"눈","4":"소나기"}
        pty=pty_labels.get(str(values.get("PTY","")),"강수 정보 없음")
        source_label="단기예보 대체값" if current.get("source")=="forecast_fallback" else "초단기실황"
        valid_time=current.get("valid_time")
        valid_label=valid_time.strftime("%Y-%m-%d %H:%M KST") if valid_time else f"{current.get('base_date','')} {current.get('base_time','')[:2]}:00 KST"
        popup=(f"<b>{html.escape(site['name'])}</b><br>기온: {html.escape(str(temperature))}°C<br>"
               f"최근 1시간 강수: {html.escape(str(rain))}<br>풍속: {html.escape(str(wind))}m/s<br>"
               f"풍향: {html.escape(str(direction))}<br>상태: {html.escape(pty)}<br>"
               f"자료: {source_label}<br>기준: {valid_label}")
        icon=(f"<div style='background:#fff;border:2px solid {color};border-radius:10px;padding:5px 7px;"
              "min-width:78px;text-align:center;box-shadow:0 2px 7px #0003;font:12px Arial,sans-serif;"
              "color:#202535;line-height:1.35;white-space:nowrap'>"
              f"<b>{html.escape(site['name'])}</b><br>🌡 {html.escape(str(temperature))}°C</div>")
        folium.Marker([lat,lon],icon=folium.DivIcon(html=icon,icon_size=(122,48),icon_anchor=(61,24)),
                      tooltip=f"{site['name']} · {pty} · 강수 {rain} · 바람 {wind}m/s",
                      popup=folium.Popup(popup,max_width=260)).add_to(weather_map)
    if len(bounds)>1:
        weather_map.fit_bounds(bounds,padding=(35,35),max_zoom=9)
    components.html(weather_map.get_root().render(),height=390,scrolling=False)


def _render_live_weather(loading_slot=None):
    if not _weather_service_key():
        if loading_slot is not None:
            loading_slot.empty()
        st.error("기상청 API 인증키를 찾지 못했습니다.")
        return
    now=datetime.now(KST)
    current_by_site={region:{} for region in WEATHER_REGIONS}
    selected_sites={}
    current_by_region={}
    forecast_by_region={}
    failures=[]
    for region,sites in WEATHER_SITES.items():
        state_key=f"weather_selected_site_{region}"
        valid_names={site["name"] for site in sites}
        if st.session_state.get(state_key) not in valid_names:
            st.session_state[state_key]=sites[0]["name"]
        selected_name=st.session_state[state_key]
        selected_site=next(site for site in sites if site["name"]==selected_name)
        selected_sites[region]=selected_site
        for site in sites:
            try:
                current_by_site[region][site["name"]]=_current_with_forecast_fallback(now,site["nx"],site["ny"])
            except KMAForecastError as exc:
                failures.append(f"{site['name']} 실황 ({_weather_error_code(exc)})")
        current_by_region[region]=current_by_site[region].get(selected_name)
        try:
            forecast_by_region[region]=_latest_short_forecast(now,selected_site["nx"],selected_site["ny"])
        except KMAForecastError as exc:
            failures.append(f"{selected_site['name']} 시간별 예보 ({_weather_error_code(exc)})")

    st.markdown("#### 지도에서 보는 현재 날씨")
    if st.button("날씨 새로고침",key="live_weather_refresh"):
        _fetch_kma_page.clear()
        st.rerun()

    map_columns=st.columns(2,gap="medium")
    for column,region in zip(map_columns,("서울","제주")):
        with column:
            st.markdown(f"##### {region}")
            _render_weather_map(region,current_by_site[region])

    st.markdown("#### 예보를 볼 지역 선택")
    st.write("원하는 지역을 선택하여 단기 예보를 확인하세요!")
    selector_columns=st.columns(2,gap="medium")
    for column,region in zip(selector_columns,("서울","제주")):
        sites=WEATHER_SITES[region]
        state_key=f"weather_selected_site_{region}"
        with column:
            st.markdown(f"##### {region}")
            button_columns=st.columns(len(sites),gap="small")
            for button_column,site in zip(button_columns,sites):
                with button_column:
                    active=st.session_state[state_key]==site["name"]
                    if st.button(site["button_label"],key=f"weather_select_{region}_{site['nx']}_{site['ny']}",
                                 type="primary" if active else "secondary",use_container_width=True):
                        st.session_state[state_key]=site["name"]
                        st.rerun()

    st.markdown("#### 선택 지점의 현재 날씨")
    metric_region_columns=st.columns(2,gap="medium")
    for column,region in zip(metric_region_columns,("서울","제주")):
        with column:
            site=selected_sites[region]
            st.markdown(f"##### {region} · {site['name']}")
            current=current_by_region.get(region)
            if not current:
                st.warning("선택한 지점의 현재 날씨 자료를 불러오지 못했습니다.")
                continue
            values=_items_by_category(current["items"],"obsrValue")
            metrics=st.columns(4)
            temperature=values.get("T1H","자료 없음")
            metrics[0].metric("기온",f"{temperature}°C" if temperature!="자료 없음" else temperature)
            metrics[1].metric("최근 1시간 강수",values.get("RN1","자료 없음"))
            wind=values.get("WSD")
            metrics[2].metric("풍속",f"{wind}m/s" if wind not in (None,"","자료 없음") else "자료 없음")
            metrics[3].metric("풍향",_wind_direction(values.get("VEC")))
            humidity=values.get("REH","자료 없음")
            source_label="단기예보 대체값" if current.get("source")=="forecast_fallback" else "초단기실황"
            st.caption(f"{site['name']} 기준 · {source_label} · 상대습도 {humidity}%")

    if failures:
        st.warning("일부 지점의 기상 자료를 불러오지 못했습니다: "+", ".join(failures))
    valid_forecasts={region:data for region,data in forecast_by_region.items() if data.get("items")}
    st.markdown("#### 선택 지점의 시간별 단기예보 (향후 24시간)")
    if valid_forecasts:
        base=next(iter(valid_forecasts.values()))
        st.caption(f"예보 발표 기준: {base['base_date'][:4]}-{base['base_date'][4:6]}-{base['base_date'][6:]} "
                   f"{base['base_time'][:2]}:00 KST · 서울은 {selected_sites['서울']['name']}, "
                   f"제주는 {selected_sites['제주']['name']} 기준 격자 예보입니다.")
        st.plotly_chart(_weather_figure(valid_forecasts,now,"TMP"),width="stretch",config={"displayModeBar":False})
        st.plotly_chart(_weather_figure(valid_forecasts,now,"PCP"),width="stretch",config={"displayModeBar":False})
        st.plotly_chart(_weather_figure(valid_forecasts,now,"WSD"),width="stretch",config={"displayModeBar":False})
    else:
        st.info("시간별 예보를 불러오지 못했습니다. 잠시 뒤 새로고침해 주세요.")
    if loading_slot is not None:
        # Remove the status line after the maps and forecast graphics are on the page.
        loading_slot.empty()


def _beta_continued_fraction(a, b, x):
    max_iterations = 300
    epsilon = 3.0e-14
    tiny = 1.0e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    result = d
    for iteration in range(1, max_iterations + 1):
        twice = 2 * iteration
        coefficient = iteration * (b - iteration) * x / ((qam + twice) * (a + twice))
        d = 1.0 + coefficient * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + coefficient / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        result *= d * c
        coefficient = -(a + iteration) * (qab + iteration) * x / ((a + twice) * (qap + twice))
        d = 1.0 + coefficient * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + coefficient / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        result *= delta
        if abs(delta - 1.0) < epsilon:
            break
    return result


def _regularized_incomplete_beta(x, a, b):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    log_factor = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    log_factor += a * math.log(x) + b * math.log1p(-x)
    factor = math.exp(log_factor)
    if x < (a + 1.0) / (a + b + 2.0):
        return factor * _beta_continued_fraction(a, b, x) / a
    return 1.0 - factor * _beta_continued_fraction(b, a, 1.0 - x) / b


def _f_test_p_value(f_statistic, df_num, df_den):
    if f_statistic < 0 or df_num <= 0 or df_den <= 0:
        return float("nan")
    x = df_den / (df_den + df_num * f_statistic)
    return _regularized_incomplete_beta(x, df_den / 2.0, df_num / 2.0)


def render_climate_comparison():
    st.title("날씨와 기후")
    loading_slot = st.empty()
    _show_loading_message(loading_slot)
    _render_live_weather(loading_slot)
    st.markdown("#### 2025년 기후 비교")

    metric = st.radio(
        "비교할 기후 지표",
        ["기온", "강수량", "상대습도"],
        horizontal=True,
        label_visibility="collapsed",
        key="climate_metric",
    )

    months = [f"{m}월" for m in range(1, 13)]
    climate_units = {
        "기온": "월평균기온 (℃)",
        "강수량": "월강수량 (mm)",
        "상대습도": "월평균 상대습도 (%)",
    }
    climate_path = DATA_DIR / "climate_monthly_2025.csv"
    with climate_path.open("r", encoding="utf-8-sig", newline="") as f:
        climate_rows = list(csv.DictReader(f))
    metric_rows = sorted(
        (row for row in climate_rows if row["지표"] == metric),
        key=lambda row: int(row["월"]),
    )
    item = {
        "unit": climate_units[metric],
        "seoul": [float(row["서울"]) for row in metric_rows],
        "jeju": [float(row["제주"]) for row in metric_rows],
    }
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=months, y=item["seoul"], name="서울 (ASOS 108)",
        mode="lines+markers", line=dict(color="#2F6BBD", width=3), marker=dict(size=8),
        hovertemplate="%{x}: %{y:.1f}<extra>서울</extra>",
    ))
    fig.add_trace(go.Scatter(
        x=months, y=item["jeju"], name="제주 (4개 지점 평균)",
        mode="lines+markers", line=dict(color="#E8893A", width=3), marker=dict(size=8),
        hovertemplate="%{x}: %{y:.1f}<extra>제주</extra>",
    ))
    fig.update_layout(
        xaxis_title="월", yaxis_title=item["unit"],
        hovermode="x unified", legend_title_text="관측 지역",
        margin=dict(l=20, r=20, t=25, b=15),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#111827"),
        xaxis=dict(showgrid=False), yaxis=dict(gridcolor="rgba(17,24,39,0.12)", rangemode="tozero" if metric != "기온" else None),
    )
    st.plotly_chart(fig, width="stretch")

    explanations = {
        "기온": "여름 기온은 비슷했지만, 겨울에는 제주가 서울보다 약 6~8℃ 더 높게 나타났다. 이는 제주가 서울보다 저위도에 있고, 주변 바다가 겨울철 기온을 완화하는 영향이 있기 때문인 것으로 보인다.",
        "강수량": "2025년 월별 자료에서 여름철 강수량은 서울이 더 많았고, 겨울·봄철에는 제주가 더 많았다. 이는 서울의 여름철 장마와 집중호우, 제주의 해양성 환경과 겨울·봄철 저기압·전선 영향 등이 작용했을 가능성이 있다.",
        "상대습도": "전반적으로 제주가 서울보다 상대습도가 높게 나타났다. 이는 바다와 인접해 대기 중 수증기 공급이 많은 해양성 환경의 영향으로 보인다.",
    }
    st.info(explanations[metric])
    st.caption("서울은 서울 지점(108), 제주는 제주·고산·성산·서귀포(184·185·188·189) 4개 지점의 월별 평균임.")
    st.caption("자료: 기상청 기상자료개방포털 2025년 월별 기온·강수량·상대습도 통계.")



def render_settlement_environment():
    st.title("교통과 주거")
    data_path = DATA_DIR / "settlement_environment_2024.csv"
    with data_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    colors = {"서울특별시": "#2F6BBD", "제주특별자치도": "#E8893A"}
    regions = [row["지역"] for row in rows]
    car_per_household = [
        int(row["자동차등록대수(대)"]) / int(row["주민등록세대수(세대)"])
        for row in rows
    ]
    stops_per_area = [
        int(row["버스정류장수(개)"]) / float(row["면적(km²)"])
        for row in rows
    ]

    columns = st.columns(2, gap="medium")
    with columns[0]:
        st.subheader("세대당 자동차 등록 대수")
        car_fig = go.Figure(go.Bar(
            x=regions,
            y=car_per_household,
            marker_color=[colors[region] for region in regions],
            text=[f"{value:.2f}대" for value in car_per_household],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{x}<br>%{y:.2f}대/세대<extra></extra>",
        ))
        car_fig.update_layout(
            yaxis_title="등록 자동차 (대/세대)",
            yaxis=dict(rangemode="tozero", gridcolor="rgba(17,24,39,0.12)"),
            showlegend=False,
            margin=dict(l=15, r=15, t=25, b=10),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#111827"),
        )
        st.plotly_chart(car_fig, width="stretch")
        st.caption("출처: 국토교통부. (2025). 「2024년 말 기준 자동차등록 통계 세부내용」")

    with columns[1]:
        st.subheader("면적당 버스 정류장 수")
        stop_fig = go.Figure(go.Bar(
            x=regions,
            y=stops_per_area,
            marker_color=[colors[region] for region in regions],
            text=[f"{value:.1f}개/㎢" for value in stops_per_area],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{x}<br>%{y:.1f}개/㎢<extra></extra>",
        ))
        stop_fig.update_layout(
            yaxis_title="버스 정류장 (개/㎢)",
            yaxis=dict(rangemode="tozero", gridcolor="rgba(17,24,39,0.12)"),
            showlegend=False,
            margin=dict(l=15, r=15, t=25, b=10),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#111827"),
        )
        st.plotly_chart(stop_fig, width="stretch")
        st.caption("출처: 한국교통안전공단. (2024). 「전국 대중교통 버스정류장 현황」")
    st.info("분석 결과, 제주도가 서울에 비해 세대당 자동차 등록 대수가 3배 이상 높았는데, 이는 오른쪽 그래프에서처럼 제주에는 버스 정류장 등 대중교통 시설이 서울에 비해 부족하기 때문에 생긴 결과라고 볼 수 있다.")

    st.subheader("통근·통학 때 주로 이용하는 교통수단")
    commute_data_path = DATA_DIR / "commute_mode_seoul_jeju_2025.csv"
    with commute_data_path.open("r", encoding="utf-8-sig", newline="") as f:
        commute_rows = list(csv.DictReader(f))
    commute_modes = list(dict.fromkeys(row["이용 교통수단"] for row in commute_rows))
    commute_by_region = {
        region: {
            row["이용 교통수단"]: float(row["비율(%)"])
            for row in commute_rows if row["지역"] == region
        }
        for region in ("서울", "제주")
    }
    commute_seoul = [commute_by_region["서울"][mode] for mode in commute_modes]
    commute_jeju = [commute_by_region["제주"][mode] for mode in commute_modes]
    commute_fig = go.Figure()
    commute_fig.add_trace(go.Bar(
        y=commute_modes, x=commute_seoul, name="서울", orientation="h",
        marker_color="#4F6FBE", text=[f"{v:.1f}%" for v in commute_seoul],
        textposition="outside", cliponaxis=False,
        hovertemplate="서울 · %{y}: %{x:.1f}%<extra></extra>",
    ))
    commute_fig.add_trace(go.Bar(
        y=commute_modes, x=commute_jeju, name="제주", orientation="h",
        marker_color="#D88A43", text=[f"{v:.1f}%" for v in commute_jeju],
        textposition="outside", cliponaxis=False,
        hovertemplate="제주 · %{y}: %{x:.1f}%<extra></extra>",
    ))
    commute_fig.update_layout(
        barmode="group", xaxis_title="통근·통학 인구 중 비율 (%)",
        xaxis=dict(range=[0, 68], gridcolor="#E7E9EF", zeroline=False),
        yaxis=dict(categoryorder="array", categoryarray=commute_modes[::-1]),
        legend=dict(orientation="h", y=1.12, x=1, xanchor="right"),
        margin=dict(l=20, r=45, t=30, b=20),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#30333D"),
    )
    st.plotly_chart(commute_fig, width="stretch")
    commute_time_path = DATA_DIR / "commute_time_2025.csv"
    with commute_time_path.open("r", encoding="utf-8-sig", newline="") as f:
        commute_time_rows = {row["지역"]: float(row["평균 통근·통학 시간(분)"]) for row in csv.DictReader(f)}
    time_cols = st.columns(2)
    time_cols[0].metric("서울 평균 통근·통학 시간", f"{commute_time_rows['서울']:.1f}분")
    time_cols[1].metric("제주 평균 통근·통학 시간", f"{commute_time_rows['제주']:.1f}분")
    st.caption(
        "값은 소수 첫째 자리 반올림 /"
        " ‘기타 단일수단’에는 화물차·철도·택시·개인형 이동장치 등이 포함됨. "
        "/ 출처: 국가데이터처 (2025) 인구주택총조사(표본)"
    )
    st.info(
        "서울은 전철·지하철 이용 비중이 가장 높고, 제주에서는 승용차·승합차 비중이 가장 높았다. "
    )

    render_rent_price_indices()
    render_housing_type_composition()


def render_rent_price_indices():
    st.subheader("전·월세 가격지수와 실거래 보증금 비교")
    metric = st.radio(
        "비교할 임대 지표",
        ["전세", "월세"],
        horizontal=True,
        label_visibility="collapsed",
        key="rent_price_metric",
    )
    index_path = DATA_DIR / "rental_price_indices_201506_202610.csv"
    median_path = DATA_DIR / "rental_transaction_deposit_medians_201506_202610.csv"
    if not median_path.exists():
        st.warning("실거래 보증금 요약 자료를 찾을 수 없습니다. download_rent_data.py를 먼저 실행해 주세요.")
        return
    with index_path.open("r", encoding="utf-8-sig", newline="") as f:
        index_rows = list(csv.DictReader(f))
    with median_path.open("r", encoding="utf-8-sig", newline="") as f:
        median_rows = list(csv.DictReader(f))

    index_field = "jeonse_index" if metric == "전세" else "monthly_index"
    median_field = "jeonse_deposit_median_manwon" if metric == "전세" else "monthly_deposit_median_manwon"
    count_field = "jeonse_count" if metric == "전세" else "monthly_count"
    index_label = "전세가격지수" if metric == "전세" else "월세통합가격지수"
    deposit_label = f"{metric} 실거래 보증금 중앙값"
    colors = {"서울": "#2F6BBD", "제주": "#E8893A"}
    median_lookup = {(row["region"], row["month"]): row for row in median_rows}
    columns = st.columns(2, gap="medium")

    for column, region in zip(columns, ["서울", "제주"]):
        series = sorted((row for row in index_rows if row["region"] == region), key=lambda row: row["month"])
        months = [row["month"] for row in series]
        index_values = [float(row[index_field]) for row in series]
        deposits = []
        transaction_counts = []
        for month in months:
            record = median_lookup.get((region, month), {})
            value = record.get(median_field, "")
            deposits.append(float(value) if value else None)
            transaction_counts.append(record.get(count_field, "0"))

        low, high = min(index_values), max(index_values)
        pad = max((high - low) * 0.08, 0.5)
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=months,
            y=index_values,
            mode="lines",
            name=index_label,
            line=dict(color=colors[region], width=3),
            hovertemplate="%{x}<br>" + index_label + " %{y:.2f}<extra></extra>",
        ))
        fig.add_trace(go.Scatter(
            x=months,
            y=deposits,
            yaxis="y2",
            mode="lines",
            name=deposit_label,
            line=dict(color=colors[region], width=2, dash="dot"),
            customdata=transaction_counts,
            hovertemplate="%{x}<br>보증금 중앙값 %{y:,.0f}만원<br>거래 %{customdata}건<extra></extra>",
        ))
        tickvals = months[::12]
        fig.update_layout(
            xaxis=dict(
                title="기준월",
                tickvals=tickvals,
                ticktext=[month[:4] for month in tickvals],
                tickangle=0,
                automargin=True,
                gridcolor="rgba(17,24,39,0.10)",
            ),
            yaxis=dict(
                title="가격지수 (2026년 6월=100)",
                range=[low - pad, high + pad],
                automargin=True,
                gridcolor="rgba(17,24,39,0.12)",
            ),
            yaxis2=dict(
                title="실거래 보증금 중앙값 (만원)",
                overlaying="y",
                side="right",
                rangemode="tozero",
                showgrid=False,
                tickformat=",.0f",
                nticks=5,
                automargin=True,
            ),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
            margin=dict(l=58, r=76, t=58, b=52),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#111827"),
            hovermode="x unified",
        )
        with column:
            st.markdown(f"#### {region} {index_label}와 보증금")
            st.plotly_chart(fig, width="stretch")

    st.caption(
        "기간: 2015년 6월~2026년 10월. 기준시점:2026년 6월=100 / "
        "출처: 한국부동산원 아파트 전세가격지수·월세통합가격지수; 국토교통부 실거래가 공개시스템 조건별 자료제공 CSV(2026.11.28 수집)."
    )
    st.info("전세, 월세 가격지수 모두 서울은 최근들어 계속해서 가파르게 상승하고 있는 반면 제주는 점차 감소하고 있는 것을 볼 수 있다. 실거래 보증금 중앙값의 경우 서울이 제주에 비해 전세는 약 2배, 월세는 약 10배 높은 것으로 나타나 서울의 확실하게 높은 집값을 확인할 수 있었다.")


def render_housing_type_composition():
    st.subheader("주택 유형 구성 비교 (2025년)")
    st.write("서울과 제주에 거주하는 일반가구를 주택 유형별 비율로 비교합니다.")
    data_path = DATA_DIR / "housing_type_composition_2025.csv"
    if not data_path.exists():
        st.warning("주택 유형 자료 파일을 찾을 수 없습니다.")
        return
    with data_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    type_order = ["단독·다가구", "아파트", "연립·다세대", "오피스텔", "기타"]
    palette = {
        "단독·다가구": "#65789B",
        "아파트": "#5B8FF9",
        "연립·다세대": "#61DDAA",
        "오피스텔": "#F6BD16",
        "기타": "#E8684A",
    }
    columns = st.columns(2, gap="medium")
    for column, region in zip(columns, ["서울", "제주"]):
        region_rows = {row["housing_type"]: row for row in rows if row["region"] == region}
        with column:
            st.markdown(f"#### {region}")
            fig = go.Figure(go.Pie(
                labels=type_order,
                values=[int(region_rows[name]["households"]) for name in type_order],
                sort=False,
                direction="clockwise",
                marker=dict(colors=[palette[name] for name in type_order], line=dict(color="#17191f", width=1)),
                textinfo="label+percent",
                textposition="inside",
                insidetextorientation="horizontal",
                hovertemplate="%{label}<br>%{value:,.0f}가구<br>%{percent}<extra></extra>",
            ))
            fig.update_layout(
                showlegend=True,
                legend=dict(orientation="h", y=-0.12, x=0.5, xanchor="center"),
                margin=dict(l=10, r=10, t=10, b=55),
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#111827"),
            )
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
            total = int(region_rows[type_order[0]]["total_households"])
            st.caption(f"일반가구 {total:,}가구 기준")
    st.caption("출처: 국가데이터처, 인구주택총조사 2025, ‘주택(오피스텔 포함)의 종류 및 주거면적별 가구(일반가구) - 시군구’.")
    st.info("서울은 아파트 비중이 높고, 제주는 단독·다가구 비중이 높았다. 이는 서울은 지가가 높기 때문에 거주 밀도가 높은 아파트 단지가 많고, 제주는 땅이 넓어 단독주택과 다가구주택이 많은 지역적 특성 때문으로 보인다. 일자리가 밀집되어있는 서울 특성상 오피스텔 비율도 제주에 비해 약 2배 높게 나타났다.")


if selected_topic == "개요":
    render_overview()
elif selected_topic == "사람들의 인식":
    render_public_perception()
elif selected_topic == "기본 정보 및 역사":
    render_basic_and_history()
elif selected_topic == "날씨와 기후":
    render_climate_comparison()
elif selected_topic == "지형과 인구":
    st.title("지형과 인구")

    st.header("(1) 지형 특색")
    render_terrain()

    st.header("(2) 인구 변화와 분포")
    render_population_distribution()

    st.header("(3) 탐색: 해발 고도와 인구 밀도는 관련이 있을까?")
    render_elevation_population_analysis()
elif selected_topic == "교통과 주거":
    render_settlement_environment()
else:
    st.title(selected_topic)


