"""Calculate mean SRTM elevation and population density by administrative area.

Run with the QGIS Python interpreter because it provides GDAL/OGR:
  python source/elevation_population_analysis.py
"""
import csv
import json
from pathlib import Path

import numpy as np
from osgeo import gdal, ogr, osr

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "datas"
OUTPUT = DATA / "elevation_population_2024Q2.csv"
SRTM = DATA / "srtm_terrain_tiles"


def area_rows(region, source_path, layer_name, tile_names, fields, source_kind):
    source = ogr.Open(str(source_path))
    if source is None:
        raise RuntimeError(f"Cannot open vector data: {source_path}")
    layer = source.GetLayerByName(layer_name) if layer_name else source.GetLayer(0)
    src_srs = layer.GetSpatialRef().Clone()
    src_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    dst_srs = osr.SpatialReference()
    dst_srs.ImportFromEPSG(4326)
    dst_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    transform = osr.CoordinateTransformation(src_srs, dst_srs)

    features = []
    if source_kind == "seoul":
        for feat in layer:
            geom = feat.GetGeometryRef().Clone()
            area_km2 = geom.GetArea() / 1_000_000
            population = int(feat.GetField("TotalPop") or 0)
            name = str(feat.GetField("ADM_NM") or "")
            district = str(feat.GetField("SGG") or "")
            code = str(feat.GetField("ADM_CD") or "")
            density = population / area_km2 if area_km2 else 0
            features.append({
                "region": "서울", "name": name, "district": district,
                "admin_code": code, "population": population,
                "area_km2": area_km2, "density": density, "geometry": geom,
            })
    else:
        with source_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        pop_csv = DATA / "jeju_eup_myeon_dong_population_2024Q2.csv"
        with pop_csv.open("r", encoding="utf-8-sig", newline="") as f:
            population_rows = {row["행정구역"]: row for row in csv.DictReader(f)}
        for feat in data["features"]:
            props = feat["properties"]
            name = str(props["area_name"])
            row = population_rows.get(name)
            if row is None:
                raise ValueError(f"No population row for Jeju area: {name}")
            geom = ogr.CreateGeometryFromJson(json.dumps(feat["geometry"], ensure_ascii=False))
            population = int(float(row["2분기 평균 인구"]))
            area_km2 = float(row["면적(km²)"])
            density = float(row["인구밀도(명/km²)"])
            features.append({
                "region": "제주", "name": name, "district": "",
                "admin_code": "", "population": population,
                "area_km2": area_km2, "density": density, "geometry": geom,
            })
        layer = None

    for item in features:
        item["geometry"].Transform(transform)

    vrt_path = f"/vsimem/{region}_srtm.vrt"
    tile_paths = [str(SRTM / tile) for tile in tile_names]
    vrt = gdal.BuildVRT(vrt_path, tile_paths)
    if vrt is None:
        raise RuntimeError(f"Could not mosaic SRTM tiles for {region}")
    width, height = vrt.RasterXSize, vrt.RasterYSize
    gt = vrt.GetGeoTransform()
    projection = vrt.GetProjection()

    mem_driver = ogr.GetDriverByName("Memory")
    vector_ds = mem_driver.CreateDataSource("")
    mem_srs = osr.SpatialReference()
    mem_srs.ImportFromEPSG(4326)
    mem_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    raster_layer = vector_ds.CreateLayer("areas", mem_srs, ogr.wkbPolygon)
    raster_layer.CreateField(ogr.FieldDefn("zone_id", ogr.OFTInteger))
    for index, item in enumerate(features, start=1):
        out_feature = ogr.Feature(raster_layer.GetLayerDefn())
        out_feature.SetField("zone_id", index)
        out_feature.SetGeometry(item["geometry"])
        raster_layer.CreateFeature(out_feature)
        out_feature = None

    mem_raster = gdal.GetDriverByName("MEM").Create("", width, height, 1, gdal.GDT_Int32)
    mem_raster.SetGeoTransform(gt)
    mem_raster.SetProjection(projection)
    mem_raster.GetRasterBand(1).Fill(0)
    gdal.RasterizeLayer(mem_raster, [1], raster_layer, options=["ATTRIBUTE=zone_id"])

    zone_ids = mem_raster.GetRasterBand(1).ReadAsArray()
    elevations = vrt.GetRasterBand(1).ReadAsArray()
    nodata = vrt.GetRasterBand(1).GetNoDataValue()
    valid = (zone_ids > 0) & (elevations != nodata) & (elevations > -100)
    counts = np.bincount(zone_ids[valid], minlength=len(features) + 1)
    sums = np.bincount(zone_ids[valid], weights=elevations[valid], minlength=len(features) + 1)

    for index, item in enumerate(features, start=1):
        if counts[index] == 0:
            raise ValueError(f"No valid SRTM pixels for {item['region']} {item['name']}")
        item["mean_elevation_m"] = float(sums[index] / counts[index])
        item["dem_pixel_count"] = int(counts[index])
        del item["geometry"]

    mem_raster = None
    vector_ds = None
    vrt = None
    gdal.Unlink(vrt_path)
    return features


def fit_summary(rows, region):
    selected = [row for row in rows if row["region"] == region]
    x = np.asarray([r["mean_elevation_m"] for r in selected], dtype=float)
    y = np.asarray([r["density"] for r in selected], dtype=float)
    slope, intercept = np.polyfit(x, y, 1)
    r = float(np.corrcoef(x, y)[0, 1])
    return {"region": region, "n": len(selected), "slope": slope,
           "intercept": intercept, "r": r, "r_squared": r * r,
           "mean_elevation_m": float(x.mean()), "mean_density": float(y.mean())}


def main():
    seoul_path = DATA / "elevation_population_source/seoul/2024.2nd_Seoul_AMD_Pop.shp"
    jeju_path = DATA / "jeju_eup_myeon_dong_population_density_2024Q2.geojson"
    seoul = area_rows(
        "seoul", seoul_path, None, ["N37E126.hgt", "N37E127.hgt"],
        fields=None, source_kind="seoul")
    jeju = area_rows(
        "jeju", jeju_path, None, ["N33E126.hgt", "N34E126.hgt"],
        fields=None, source_kind="jeju")
    rows = seoul + jeju
    fieldnames = ["region", "name", "district", "admin_code", "population",
                  "area_km2", "density", "mean_elevation_m", "dem_pixel_count"]
    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} administrative areas to {OUTPUT}")
    for region in ("서울", "제주"):
        print(json.dumps(fit_summary(rows, region), ensure_ascii=False))


if __name__ == "__main__":
    main()

