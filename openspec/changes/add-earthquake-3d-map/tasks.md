## 1. 変換スクリプト（CSV → GeoJSON）  — GitHub Issue #1

- [ ] 1.1 `scripts/convert.py` を追加: `data/earthquake.csv` を `csv.DictReader` で読み、既定出力を `viewer/public/earthquake.geojson` とし、両パスを argv で上書き可能にする。
- [ ] 1.2 各 feature を構築: `Point` ジオメトリ `[float(longitude), float(latitude), -float(depth) * 1000]`、プロパティ `place`（str）、`time`（str、無加工）、`depth`（float km）、`mag`（float）、加えて `id` と `magType`。
- [ ] 1.3 `latitude` / `longitude` / `depth` のパースに失敗した行はスキップ: `row N skipped: <reason>` を stderr に警告して続行、終了コード 0。
- [ ] 1.4 サマリ `converted <rows> rows -> <features> features` を stdout に出す。GeoJSON は `ensure_ascii=False` で書き出す。
- [ ] 1.5 コミット済みの CSV で実行し、135 feature、妥当な JSON、座標順 `[lon, lat, -depth_m]`、必須プロパティがスペック通り JSON 数値／文字列であることを確認する。

## 2. ベクタタイル生成（GeoJSON → PMTiles）  — GitHub Issue #2

- [ ] 2.1 `scripts/build_tiles.sh` を追加: `tippecanoe -o viewer/public/earthquake.pmtiles -l earthquakes -zg --drop-rate=0 --no-tile-size-limit --no-feature-limit --force viewer/public/earthquake.geojson`。`--drop-rate=0` で低ズームでも点を間引かせない。`--drop-densest-as-needed` 等は使わない。入力・出力パスは引数で上書き可能に。
- [ ] 2.2 スクリプト冒頭で `tippecanoe` の存在を確認し、無ければインストール手順を案内して終了コード非0で終わる。
- [ ] 2.3 現データで実行し、`.pmtiles` が生成されること、ソースレイヤー名が `earthquakes` であること、**最小ズームを含む全ズームで**一意な地物数が 135 であること（drop-rate による欠落なし）、`depth` / `mag` が数値型で保持されていることを確認する（`pmtiles` CLI や `tippecanoe-decode` で検査）。
- [ ] 2.4 `--drop-rate=0` を維持する理由と、将来ポイント数が増えたときの調整方針（間引きより先に最大ズーム引き上げ／プロパティ削減）をスクリプト内コメントと README に残す。

## 3. ビューアのスキャフォールド  — GitHub Issue #3

- [ ] 3.1 `viewer/` 配下に Vite + TypeScript アプリを作成（`index.html`、`tsconfig.json`、`vite.config.ts`、`src/`）。
- [ ] 3.2 依存を追加: `maplibre-gl`、`@deck.gl/core`、`@deck.gl/layers`、`@deck.gl/mapbox`、`pmtiles`。開発依存 `vite`、`typescript`。既知の良い MapLibre v5 + deck.gl v9 の組み合わせを固定する。
- [ ] 3.3 npm スクリプトを追加: `convert`、`tiles`、`data`（`convert` → `tiles`）、`dev`、`build`、`preview`。
- [ ] 3.4 `.gitignore` に追加: `viewer/public/earthquake.geojson`、`viewer/public/earthquake.pmtiles`、`node_modules`、`dist`。

## 4. 地図  — GitHub Issue #4

- [ ] 4.1 `src/map.ts` の `createMap()`: `pmtiles` の `Protocol` を `addProtocol('pmtiles', ...)` で登録。ラスタソース1つ `mierune_mono` → `https://tile.mierune.co.jp/mierune_mono/{z}/{x}/{y}.png`、`tileSize: 256`、MIERUNE + OpenStreetMap の `attribution` を持つインラインスタイルの MapLibre `Map`。
- [ ] 4.2 カメラ: `hash: 'map'` を有効化。ハッシュ未指定時のみ太平洋上を中心にした世界規模の低ズーム、`pitch: 55` を適用、`maxPitch: 85`。`NavigationControl({ visualizePitch: true })`、`ScaleControl`、compact な `AttributionControl` を追加。
- [ ] 4.3 固定した MapLibre バージョンが `map.transform` を隠している場合のみ `exposeTransform` シム（参考から移植）を追加。インストール済みバージョンに対して確認する。

## 5. ベクタタイルソース + データレイヤー  — GitHub Issue #5

- [ ] 5.1 `src/depthColor.ts`: `depthColor(km): [r,g,b]`。約5ストップの暖色→寒色ランプを 0〜700 km で線形補間。
- [ ] 5.2 `src/hypocenter3d.ts`: `map.addSource('earthquakes', { type: 'vector', url: 'pmtiles://.../earthquake.pmtiles' })`。`querySourceFeatures` にタイルを取得させるため、透明の `circle` レイヤー（`circle-opacity: 0`）を1枚追加。
- [ ] 5.3 `map.on('sourcedata')` / `map.on('moveend')` を requestAnimationFrame でまとめ、`querySourceFeatures('earthquakes', { sourceLayer: 'earthquakes' })` で feature を収集。`id`（無ければ丸めた座標）で重複排除し、`{ id, position: [lng, lat, -Number(depth)*1000], color: depthColor(depth), props: {place,time,depth,mag} }` を `Map` に蓄積（削除しない）。
- [ ] 5.4 キャッシュ上限 `MAX_POINTS`（例 300,000）。超過時は挿入順で古いものから削除。
- [ ] 5.5 キャッシュ値から `ScatterplotLayer` を1つ組み立て、`new MapboxOverlay({ interleaved: true, layers: [...] })` 経由で描画（`getPosition`、`getFillColor`、定数 `getRadius` + `radiusMinPixels`/`radiusMaxPixels`、`billboard: true`、`pickable: true`）。任意で `mag` により半径をスケール。
- [ ] 5.6 全タイル読み込み後、描画される一意な点数が 135 と一致すること、パン・ズームで点が追加され、タイル破棄後も既存の点が残ることを確認する。傾けたとき点が鉛直方向に分離することを確認する。

## 6. ポップアップ  — GitHub Issue #6

- [ ] 6.1 `src/popup.ts`: `map.on('click')` で `overlay.pickObject({ x, y, radius: 5 })` を呼ぶ。
- [ ] 6.2 ヒット時、キャッシュエントリの `props` から `[lon, lat]` に MapLibre `Popup` を開き、`place` をタイトルに、`time`（生の ISO + `toLocaleString()`）、`depth`（km）、`mag` のリストを表示。
- [ ] 6.3 現在のビュー状態から組み立てた `WebMercatorViewport` を使い、地表／深さの投影差分からピクセル `offset` を計算（参考の `popup.ts` を移植）。`map.on('move')` で再計算する。
- [ ] 6.4 空の地図クリックまたは閉じるボタンでポップアップを削除。値がクリックした feature と一致することを確認する。

## 7. テーマ（ライト／ダーク）  — GitHub Issue #7

- [ ] 7.1 `src/style.css` を CSS カスタムプロパティ（`--bg` / `--fg` / `--panel` / `--border` など）で組み、`:root` と `:root[data-theme="dark"]` で値を差し替える。凡例・ポップアップ・ページ背景はこれらの変数のみを参照する（`.maplibregl-popup-content` も変数で上書き）。
- [ ] 7.2 `src/theme.ts`: 現在のテーマを保持し `document.documentElement` に `data-theme` を設定。初期値は「URL ハッシュ > `prefers-color-scheme`」。テーマ変更を購読できるようにする。
- [ ] 7.3 `src/theme.ts`: ダーク時に背景ラスタレイヤーの paint を `raster-brightness-max ≈ 0.55` / `raster-contrast ≈ -0.1` / `raster-saturation ≈ -0.2` に、ライト時は既定へ、`map.setPaintProperty` で切り替える（スタイル再構築なし）。
- [ ] 7.4 `src/ui/themeToggle.ts`: 地図右上にライト／ダーク切替ボタンを追加し、`theme.ts` に反映する。
- [ ] 7.5 両テーマで、震源点・凡例・ポップアップが判読できること、切替でカメラと deck.gl レイヤーが影響を受けないことを確認する。

## 8. URL ハッシュによる状態の保存  — GitHub Issue #8

- [ ] 8.1 `createMap()` に `hash: 'map'` を設定（カメラは `#map=z/lat/lng/bearing/pitch` を MapLibre が管理）。
- [ ] 8.2 `src/urlState.ts`: 起動時に `location.hash` の `theme` キーを読み、`theme.ts` の初期値へ渡す。
- [ ] 8.3 `src/urlState.ts`: テーマ変更時、現在のハッシュを読み直してマージし、`history.replaceState` で `theme` キーのみ更新（履歴を増やさない、`map` キーには触れない）。
- [ ] 8.4 カメラ状態を含むハッシュがある場合、初期 pitch を適用せずハッシュのカメラを優先することを確認する。
- [ ] 8.5 地図移動・回転・傾け・テーマ切替でハッシュが更新され、リロードおよび別タブでの URL 共有で同じカメラ状態・テーマに復元されることを確認する。

## 9. 凡例と仕上げ  — GitHub Issue #9

- [ ] 9.1 `src/legend.ts`: 深さランプをラベル（0 / 70 / 300 / 700 km）に対応させた静的な隅の凡例（配色は `style.css` の変数に従う）。
- [ ] 9.2 `src/main.ts` で全体を配線。開発サーバがコンソールエラーなしで読み込まれ、震源点が描画されることを確認する。

## 10. ドキュメントと検証  — GitHub Issue #10

- [ ] 10.1 `README.md`: 前提条件（Node、Python 3、`tippecanoe`）、`npm install`、`npm run convert`、`npm run tiles`（または `npm run data`）、`npm run dev`、`npm run build`。MIERUNE 背景地図と USGS データ出典、テーマ切替とハッシュ共有について明記する。
- [ ] 10.2 `specs/earthquake-3d-map/spec.md` と `specs/earthquake-data-conversion/spec.md` の各シナリオに対する手動確認。
- [ ] 10.3 `openspec validate add-earthquake-3d-map --strict` を実行し、問題があれば修正する。
