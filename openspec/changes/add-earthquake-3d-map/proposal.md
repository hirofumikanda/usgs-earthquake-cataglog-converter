## Why

`data/earthquake.csv` は、USGS の地震カタログからダウンロードした直近10年間の M7.0 以上の地震データ
（135行）である。表形式のままでは深さ方向の分布が見えない。震源（hypocenter）を傾けた3D地図上に
プロットすることで、大地震の鉛直分布 — 浅い地殻内地震と、深い沈み込み帯の地震 — が一目で読み取れる
ようになる。

## What Changes

- `data/earthquake.csv`（USGS の CSV 形式）を読み込み、震源点の GeoJSON `FeatureCollection` に変換する
  Python スクリプトを追加する。`place` / `time` / `depth` / `mag`（と補助的な数フィールド）を
  feature のプロパティとして保持する。
- GeoJSON を **ベクタタイル（PMTiles、tippecanoe で生成）** に変換するステップを追加する。将来
  ポイント数が増えても配信・描画がスケールするようにするための土台。深さ・マグニチュード等は
  タイルの feature プロパティとして保持する（MVT ジオメトリは2Dのため、深さは属性で運ぶ）。
- 震源を3D地図として描画する Vite + TypeScript 製ビューアを追加する:
  - **MapLibre GL JS** の背景地図。深さが見えるよう初期状態から傾け（pitch）て表示する。
  - ベクタタイル（`pmtiles://` ソース）を **MapLibre のベクタソース**として読み込み、
    `map.querySourceFeatures()` で feature を収集して上限付きキャッシュに蓄積する
    （参考リポジトリの `hypocenter3d.ts` パターン）。
  - **deck.gl** の `ScatterplotLayer` を **`MapboxOverlay`**（`@deck.gl/mapbox`、interleaved モード）
    経由で追加し、各点を `[longitude, latitude, -depth]` に配置して震源を地表より下に置く。
  - 点の色で深さを表現する（浅い→深いのグラデーション）。凡例で色と深さの対応を示す。
  - 点をクリックすると `place` / `time` / `depth` / `mag` を表示するポップアップを開く。
  - 背景地図: MIERUNE モノクロラスタタイル
    （`https://tile.mierune.co.jp/mierune_mono/{z}/{x}/{y}.png`）。MIERUNE / OSM の必須クレジットを表示する。
  - **ライト／ダークのテーマ切替**（参考リポジトリの `themeToggle` 相当）。背景ラスタの描画と
    UI（凡例・ポップアップ・コントロール）の配色をテーマに追従させる。
  - **URL ハッシュによる状態の保存**（参考の `urlState` 相当）。カメラ位置（ズーム／緯度経度／
    bearing／pitch）とテーマをハッシュに書き、リロードや共有リンクで復元できるようにする。
- プロジェクトの土台を追加する: ビルド・実行・変換手順を書いた `README`、`package.json`、Vite 設定。

これはゼロからの追加であり、既存の挙動は変更しない。

## Capabilities

### New Capabilities

- `earthquake-data-conversion`: USGS の M7.0 以上の地震 CSV を、Web 地図に適した GeoJSON 点
  FeatureCollection、およびそれを元にしたベクタタイル（PMTiles）に変換する。プロパティ対応・
  座標順・単位の扱い・タイル生成パラメータを定義する。
- `earthquake-3d-map`: 変換後の震源を、ベクタタイルから読み込んでインタラクティブな3D地図として
  表示するブラウザビューア（MapLibre GL JS + deck.gl + MapboxOverlay）。深さに基づく配置と着色、
  クリックによる属性表示ポップアップ、MIERUNE モノクロ背景地図、ライト／ダークのテーマ切替、
  URL ハッシュによる状態の保存を備える。

### Modified Capabilities

_なし — 既存のスペックは存在しない。_

## Impact

- **新規依存**: `maplibre-gl`、`deck.gl`（`@deck.gl/core`、`@deck.gl/layers`、`@deck.gl/mapbox`）、
  `pmtiles`（ベクタタイルのプロトコル登録）、`vite`、`typescript`。
- **新規ツール**: 変換スクリプト用の Python 3（標準ライブラリのみ）、ベクタタイル生成用の
  `tippecanoe`（外部バイナリ。Homebrew / apt などで別途インストール）。
- **新規ファイル**: `scripts/`、`viewer/`（Vite アプリ）、生成物 `viewer/public/earthquake.geojson` と
  `viewer/public/earthquake.pmtiles`、`package.json`、`README.md`。
- **データ**: `data/earthquake.csv` は読み取り専用の入力。生成される GeoJSON と PMTiles はビルド成果物。
- **外部サービス**: MIERUNE タイルサーバ（背景地図）— クレジット表示義務がある。
