#!/usr/bin/env python3
"""USGS の地震 CSV を、3D マップビューア用の GeoJSON 点 FeatureCollection に変換する。

入力は USGS Search の「CSV」エクスポート（`time,latitude,longitude,depth,mag,...`）。
出力は GeoJSON `FeatureCollection`。ジオメトリは `[longitude, latitude, -depth_m]` の
`Point`（震源を地表より下に置く。深さ km × -1000）。深さはベクタタイル化で 2D に
なるため、`depth` プロパティにも数値のまま残す。

使い方:
    python3 scripts/convert.py [入力CSV] [出力GeoJSON]

いずれの引数も省略可。既定は `data/earthquake.csv` -> `viewer/public/earthquake.geojson`。

標準ライブラリのみに依存する。
"""

import csv
import json
import sys
from pathlib import Path

DEFAULT_INPUT = "data/earthquake.csv"
DEFAULT_OUTPUT = "viewer/public/earthquake.geojson"


def build_feature(row):
    """CSV 1 行 -> GeoJSON Feature。座標系フィールドが不正なら ValueError を送出する。"""
    lon = float(row["longitude"])
    lat = float(row["latitude"])
    depth_km = float(row["depth"])

    return {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            # GeoJSON は [経度, 緯度, 標高]。標高 = 深さ(km) を負のメートルへ。
            "coordinates": [lon, lat, -depth_km * 1000],
        },
        "properties": {
            "place": row.get("place", ""),
            "time": row.get("time", ""),  # 元の ISO 8601 UTC をそのまま保持
            "depth": depth_km,
            "mag": float(row["mag"]),
            "id": row.get("id", ""),
            "magType": row.get("magType", ""),
        },
    }


def convert(input_path, output_path):
    features = []
    rows = 0

    with open(input_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        # DictReader の行番号はヘッダを 1 行目として数える。
        for line_no, row in enumerate(reader, start=2):
            rows += 1
            try:
                features.append(build_feature(row))
            except (ValueError, TypeError, KeyError) as exc:
                print(
                    f"warning: row {line_no} skipped: {exc}",
                    file=sys.stderr,
                )

    collection = {"type": "FeatureCollection", "features": features}

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(collection, f, ensure_ascii=False)
        f.write("\n")

    print(f"converted {rows} rows -> {len(features)} features")


def main(argv):
    input_path = argv[1] if len(argv) > 1 else DEFAULT_INPUT
    output_path = argv[2] if len(argv) > 2 else DEFAULT_OUTPUT
    convert(input_path, output_path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
