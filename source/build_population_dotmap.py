"""Download monthly KOSIS population and build separate Seoul/Jeju dot-map assets.

Run with QGIS Python (GDAL/OGR is used to sample points inside boundaries).
The script reads KOSIS_API_KEY from the project .env and never prints it.
"""
import json
import math
import random
import re
from pathlib import Path

import requests
from osgeo import ogr, osr

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "datas"
OUT = DATA / "population_dotmap_data.json"
BOUNDARY_OUT = DATA / "population_dotmap_boundaries.geojson"
DOT_VALUES = {"서울": 3000, "제주": 500}
PERIODS = {"서울": ("200801", "202611"), "제주": ("201207", "202611")}
API_URL = "https://kosis.kr/openapi/Param/statisticsParameterData.do"
META_URL = "https://kosis.kr/openapi/statisticsData.do"


def read_api_key():
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        if line.strip().startswith("KOSIS_API_KEY="):
            key = line.split("=", 1)[1].strip().strip("\"'")
            if key:
                return key
    raise RuntimeError("KOSIS_API_KEY를 프로젝트 .env에서 찾을 수 없습니다.")


def api_json(url, params):
    response = requests.get(url, params=params, timeout=120)
    response.raise_for_status()
    result = response.json()
    if isinstance(result, dict) and result.get("err"):
        raise RuntimeError(result.get("errMsg", result["err"]))
    if not isinstance(result, list):
        raise RuntimeError("KOSIS 응답 형식이 예상과 다릅니다.")
    return result


def normalize(value):
    return re.sub(r"\s+", "", str(value or ""))


def table_meta(key, table_id):
    return api_json(META_URL, {
        "method": "getMeta", "apiKey": key, "format": "json", "jsonVD": "Y",
        "orgId": "101", "tblId": table_id, "type": "ITM",
    })


def load_boundaries():
    boundaries = {"서울": {}, "제주": {}}
    seoul_geo = json.loads((DATA / "seoul_gu_boundaries.geojson").read_text(encoding="utf-8-sig"))
    for feature in seoul_geo["features"]:
        name = str(feature["properties"].get("name", "")).strip()
        if not name:
            continue
        geom = ogr.CreateGeometryFromJson(json.dumps(feature["geometry"]))
        key = normalize(name)
        boundaries["서울"][key] = {"key": key, "name": name, "geometry": geom}

    jeju_geo = json.loads((DATA / "jeju_eup_myeon_dong_population_density_2024Q2.geojson").read_text(encoding="utf-8-sig"))
    for feature in jeju_geo["features"]:
        name = str(feature["properties"].get("area_name", "")).strip()
        if not name:
            continue
        geom = ogr.CreateGeometryFromJson(json.dumps(feature["geometry"]))
        key = normalize(name)
        boundaries["제주"][key] = {"key": key, "name": name, "geometry": geom}
    return boundaries


def month_range(first, last):
    year, month = int(first[:4]), int(first[4:])
    end_year, end_month = int(last[:4]), int(last[4:])
    result = []
    while (year, month) <= (end_year, end_month):
        result.append(f"{year:04d}{month:02d}")
        month += 1
        if month == 13:
            year += 1
            month = 1
    return result


def area_codes(meta, region, boundaries):
    if region == "서울":
        return [row["ITM_ID"] for row in meta
                if row.get("OBJ_ID") == "A" and row.get("UP_ITM_ID") == "11"
                and normalize(row.get("ITM_NM")) in boundaries[region]]
    return [row["ITM_ID"] for row in meta
            if row.get("OBJ_ID") == "A" and str(row.get("ITM_ID", "")).startswith("501")
            and len(str(row.get("ITM_ID", ""))) == 10
            and normalize(row.get("ITM_NM")) in boundaries[region]]


def population_rows(key, region, codes, start, end):
    table_id = "DT_1B04006" if region == "서울" else "DT_1B04005N"
    age_total = "000" if region == "서울" else "0"
    return api_json(API_URL, {
        "method": "getList", "apiKey": key, "format": "json", "jsonVD": "Y",
        "orgId": "101", "tblId": table_id, "itmId": "T2", "prdSe": "M",
        "startPrdDe": start, "endPrdDe": end,
        "objL1": "+".join(codes), "objL2": age_total,
    })


def polygon_parts(geometry):
    if ogr.GT_Flatten(geometry.GetGeometryType()) == ogr.wkbPolygon:
        return [geometry]
    parts = []
    for index in range(geometry.GetGeometryCount()):
        parts.extend(polygon_parts(geometry.GetGeometryRef(index)))
    return parts


def random_points(geometry, count, seed):
    if count <= 0:
        return []
    parts = [part for part in polygon_parts(geometry) if part.GetArea() > 0]
    if not parts:
        return []
    rng = random.Random(seed)
    weights = [part.GetArea() for part in parts]
    point = ogr.Geometry(ogr.wkbPoint)
    coords = []
    attempts = 0
    while len(coords) < count and attempts < max(5000, count * 400):
        part = rng.choices(parts, weights=weights, k=1)[0]
        min_x, max_x, min_y, max_y = part.GetEnvelope()
        x, y = rng.uniform(min_x, max_x), rng.uniform(min_y, max_y)
        point.SetPoint_2D(0, x, y)
        if part.Contains(point):
            coords.append([round(y, 6), round(x, 6)])
        attempts += 1
    return coords


def main():
    key = read_api_key()
    boundaries = load_boundaries()
    regions = {}
    boundary_features = []

    for region in ("서울", "제주"):
        first, last = PERIODS[region]
        months = month_range(first, last)
        table_id = "DT_1B04006" if region == "서울" else "DT_1B04005N"
        meta = table_meta(key, table_id)
        codes = area_codes(meta, region, boundaries)
        if len(codes) != len(boundaries[region]):
            raise RuntimeError(f"{region} 경계 {len(boundaries[region])}개 중 KOSIS 월별 코드 {len(codes)}개만 연결됩니다.")
        print(f"{region}: {first}–{last} 월별자료 조회 ({len(codes)}개 구역)")
        rows = population_rows(key, region, codes, first, last)
        series = {area_key: {} for area_key in boundaries[region]}
        all_total = {}
        for row in rows:
            month = str(row.get("PRD_DE", ""))
            area_key = normalize(row.get("C1_NM"))
            try:
                value = int(float(str(row["DT"]).replace(",", "")))
            except (KeyError, TypeError, ValueError):
                continue
            if month not in months:
                continue
            all_total[month] = all_total.get(month, 0) + value
            if area_key in series:
                series[area_key][month] = value
        coverage = {}
        for month in months:
            present = sum(series[name].get(month, 0) for name in series)
            denom = all_total.get(month, 0)
            coverage[month] = round(present / denom, 4) if denom else 0.0
        positions = {}
        for area_key, item in boundaries[region].items():
            max_population = max(series[area_key].values(), default=0)
            count = math.ceil(max_population / DOT_VALUES[region])
            positions[area_key] = random_points(item["geometry"], count, f"{region}:{area_key}")
            simplified = item["geometry"].SimplifyPreserveTopology(0.0005)
            if simplified is None or simplified.IsEmpty():
                simplified = item["geometry"]
            boundary_features.append({
                "type": "Feature",
                "properties": {"region": region, "name": item["name"], "key": area_key},
                "geometry": json.loads(simplified.ExportToJson()),
            })
        regions[region] = {
            "months": months,
            "dot_value": DOT_VALUES[region],
            "coverage": coverage,
            "areas": {area: [series[area].get(month, 0) for month in months] for area in series},
            "dots": positions,
        }
        print(f"  반환 {len(rows):,}행, 월별 범위 {len(months)}개월, "
              f"첫/마지막 연결률 {coverage[months[0]] * 100:.1f}% / {coverage[months[-1]] * 100:.1f}%")

    BOUNDARY_OUT.write_text(json.dumps({"type": "FeatureCollection", "features": boundary_features},
                                       ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    output = {
        "source": {
            "seoul": "KOSIS DT_1B04006, 총인구수, 시군구별 월간 주민등록인구 (2008.01~2026.11)",
            "jeju": "KOSIS DT_1B04005N, 총인구수, 읍면동별 월간 주민등록인구 (2012.07~2026.11)",
            "boundaries": "서울 자치구 25개, 제주 읍면동 43개 최신 제공 경계",
        },
        "regions": regions,
    }
    OUT.write_text(json.dumps(output, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"완료: {OUT}")


if __name__ == "__main__":
    main()
