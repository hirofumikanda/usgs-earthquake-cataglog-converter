## Context

動機は `proposal.md` の Why を参照。入力は `data/earthquake.csv`（USGS Search の「CSV」エクスポート、
データ135行）。関係する列: `time`（ISO 8601 UTC）、`latitude`、`longitude`、`depth`（km）、`mag`、
`magType`、`id`、`place`、`type`（全行 `earthquake`）。実測レンジ: 深さ 5.6〜670.8 km、mag 7.0〜8.8。

現在のデータは135点だが、将来的に対象期間やマグニチュード閾値を広げてポイント数が桁で増える可能性が
ある。そのため、参考プロジェクト（`shiwaku/jma-earthquake-data-converter`、約500万件を扱う）と同じく
**ベクタタイル配信を前提**にする。参考から踏襲する構成:

- CSV → GeoJSON → ベクタタイル（PMTiles、tippecanoe 生成）の変換パイプライン。
- ビューアは MapLibre のベクタソースでタイルを読み込み、`querySourceFeatures()` で feature を収集して
  上限付きキャッシュに蓄積し、そこから deck.gl `ScatterplotLayer` を組み立てて `MapboxOverlay`
  （interleaved）で描画する（参考の `hypocenter3d.ts`）。
- 深さは MVT ジオメトリに載せられない（2Dのみ）ため `depth` プロパティで運び、`[lng, lat, -depth×1000]`
  の組み立ては JS 側で行う。
- 深さの配色、深さを考慮したポップアップのオフセット（参考の `popup.ts`）。

参考と違う点:

- データの出典・スキーマが異なる（USGS の英語 CSV vs JMA の固定長）。プロパティ名は英語のまま。
- タイル形式は MLT ではなく PMTiles（tippecanoe が直接出力でき、静的ホスティングで完結する）。
- データが小さいため、キャッシュに全プロパティ（`place`/`time`/`depth`/`mag`）を載せてよい。参考が
  プロパティを持たず再クエリするのは500万点でのメモリ対策。

制約:
- 背景地図は MIERUNE モノクロラスタタイルに固定。
- ポップアップに表示するのは `place` / `time` / `depth` / `mag` の4項目のみ。
- `tippecanoe` は pip では入らない外部バイナリ。

## Goals / Non-Goals

**Goals:**
- CSV → GeoJSON → PMTiles の再現可能な変換パイプライン。
- ベクタタイルからプログレッシブに震源を読み込み、3D描画するビューア。将来ポイント数が増えても
  同じ経路でスケールする。
- 参考の deck.gl／MapboxOverlay の合成方法と深さの扱いを踏襲した、小さく読みやすい実装。

**Non-Goals:**
- USGS カタログの自動ダウンロードや更新（CSV はコミット済みの入力）。
- ベクタタイルのサーバサイド動的生成やタイル API（静的 PMTiles を書き出すのみ）。
- クラスタリング、ヒートマップ、LOD による表示切替。
- 背景地図の切替（複数タイルセットの選択）、地震検索 — 参考には存在するが今回は要求されていない。
- 時系列アニメーションやフィルタ UI。
- テーマや状態をブラウザストレージ（localStorage 等）へ永続化すること — 状態は URL ハッシュのみで
  持つ。

## Decisions

### 1. 変換パイプライン: CSV → GeoJSON → PMTiles

2つのステップに分ける。

- `scripts/convert.py`（Python、標準ライブラリのみ）: `data/earthquake.csv` を `csv.DictReader` で
  読み、`viewer/public/earthquake.geojson` を書き出す。既定パスは argv で上書き可能。
  - ジオメトリ: `[lon, lat, -depth_km * 1000]` の `Point`（GeoJSON 直読み経路のため標高も入れるが、
    タイル化では捨てられる）。
  - プロパティ: `place`（str）、`time`（str、無加工）、`depth`（float、km）、`mag`（float）、加えて
    `id` と `magType`。数値は JSON 数値で出力する。
  - 不正な行: 行ごとのパースを `try/except (ValueError, TypeError)` で囲み、`warning: row N skipped:
    <reason>` を stderr に出して続行。`converted 135 rows -> 135 features` を stdout に出す。
- `scripts/build_tiles.sh`（または npm スクリプト内の1行）: `tippecanoe` で GeoJSON → PMTiles。
  - `tippecanoe -o viewer/public/earthquake.pmtiles -l earthquakes -zg --drop-rate=0
    --no-tile-size-limit --no-feature-limit --force viewer/public/earthquake.geojson`
  - **`--drop-rate=0` を必ず付ける**。tippecanoe は既定でズームを下げるほど点をレート間引きするため、
    これを 0 にして低ズームでも全点を保持する。`--no-tile-size-limit` / `--no-feature-limit` と
    合わせ、`--drop-densest-as-needed` の類は使わない（点を落とすため）。`-zg` で最大ズームを自動決定。
  - ポイント数が桁で増えてタイルが肥大化した場合の調整は将来の別変更で扱う。その場合でも点数の
    完全性を優先し、間引きより先に最大ズームの引き上げやプロパティの削減を検討する。この方針を
    README とスクリプトのコメントに残す。
  - `tippecanoe` はプロパティの数値型を保持する（`depth`/`mag` は数値として読み出せる）。
- 検討した代替案:
  - Node スクリプトで統一 — 却下（ユーザーが Python を選択済み。変換は標準ライブラリで依存ゼロ）。
  - `csv2geojsonseq` + MLT（参考と同じ）— 却下。MLT デコーダは参考リポジトリ外では扱いにくく、
    PMTiles なら `pmtiles` JS ライブラリと MapLibre 標準サポートで完結する。
  - ブラウザ内で GeoJSON を丸読み（タイル化なし）— 却下。ユーザー要件が「ビューアもベクタタイル前提」。

### 2. ビューアのスタック: Vite + TypeScript

`viewer/` を独立した Vite アプリにする。依存: `maplibre-gl`、`@deck.gl/core`、`@deck.gl/layers`、
`@deck.gl/mapbox`、`pmtiles`。開発依存として `vite` + `typescript`。互いに互換なメジャーバージョンを
固定する（MapLibre GL JS v5 系 + deck.gl v9 — 参考が動作確認している組み合わせ）。

npm スクリプト: `convert`（`python3 scripts/convert.py`）、`tiles`（tippecanoe 実行）、
`data`（`convert` → `tiles` を連続実行）、`dev`、`build`、`preview`。

### 3. 地図の初期化

MapLibre `Map` に、ラスタソース1つを含むインラインのスタイルオブジェクトを渡す（外部スタイル JSON は
使わない）:

```
sources: {
  mierune-mono: {
    type: 'raster',
    tiles: ['https://tile.mierune.co.jp/mierune_mono/{z}/{x}/{y}.png'],
    tileSize: 256,
    attribution: 'Maps © <a href="https://mierune.co.jp/">MIERUNE</a>, Data © <a href="https://openstreetmap.org/copyright">OpenStreetMap contributors</a>',
  }
}
```

カメラ: 太平洋の「環太平洋火山帯」が収まる中心（例: `[150, 10]`）、`zoom ~1.7`、`pitch: 55`、
`maxPitch: 85`、`bearing: 0`。`NavigationControl({ visualizePitch: true })` と `ScaleControl`。
`AttributionControl` は compact。

`pmtiles` の `Protocol` を `addProtocol('pmtiles', protocol.tile)` で登録する（`createMap` 内、
`Map` 生成前）。

固定した MapLibre のメジャーバージョンが `map.transform` を `map._camera` 配下に移していた場合
（参考が MapLibre 6 について記録している）、`@deck.gl/mapbox` が `transform.height` を読めるよう、
同じ `exposeTransform` シムを追加する。これが必要かは固定バージョン次第 — tasks の確認項目とする。

### 4. ベクタタイルソース + deck.gl レイヤー（参考 `hypocenter3d.ts` の移植）

- MapLibre のベクタソースを追加する。PMTiles は TileJSON 経由で渡す:
  `map.addSource('earthquakes', { type: 'vector', url: 'pmtiles://<path>/earthquake.pmtiles' })`。
  タイルを画面に出すための MapLibre レイヤーは不要（ソースはタイルローダとしてのみ使う）。ただし
  `querySourceFeatures` はソースを参照するレイヤーが1つも無いとタイルを取得しないため、
  `circle` レイヤーを `paint: { 'circle-opacity': 0 }` で1枚置く（点は deck.gl 側で描く）。
- `MapboxOverlay({ interleaved: true, layers: [] })` を1つ `map.addControl` で追加。
- feature 収集: `map.on('sourcedata')` / `map.on('moveend')` を requestAnimationFrame でまとめて
  `map.querySourceFeatures('earthquakes', { sourceLayer: 'earthquakes' })` を実行。
  - 各 feature を `id`（`地震ID` 相当。無ければ座標を丸めた文字列）で重複排除し、`Map` に蓄積する。
  - キャッシュエントリ: `{ id, position: [lng, lat, -depth*1000], color: depthColor(depth),
    props: { place, time, depth, mag } }`。
  - キャッシュ上限 `MAX_POINTS`（例 300,000）。超過分は挿入順で古いものから削除。
- 描画: キャッシュの値から `ScatterplotLayer` を1つ組み立てて `overlay.setProps({ layers: [...] })`。
  - `getPosition: d => d.position`、`getFillColor: d => d.color`、`getRadius` 定数 +
    `radiusMinPixels` / `radiusMaxPixels` クランプ、`billboard: true`、`pickable: true`。
  - 任意で `mag` により半径をスケール。
- 検討した代替案: `@deck.gl/geo-layers` の `MVTLayer` + PMTiles ローダで直接読む。`renderSubLayers` を
  差し替えれば3D点も描けるが、MapLibre 背景との合成・ピッキング・キャッシュ制御は参考の
  querySourceFeatures 方式のほうが実績があり、`hypocenter3d.ts` をほぼそのまま移植できる。MVTLayer は
  代替として design に残すのみ。

### 5. 深さの配色

`[r,g,b]` を返す `depthColor(km)` 関数で、ColorBrewer 系のランプ（例: Spectral、暖色→寒色）を
`0〜700 km`（今回の最大は約671）で線形補間する。追加依存なしの約5ストップ手書き補間。隅に静的な
HTML/CSS の凡例を置き、ストップのラベル（0、70、300、700 km）を並べる。

### 6. クリック → ポップアップ

`map.on('click', ...)` → `overlay.pickObject({ x, y, radius: 5 })`（点が小さいので pick 半径を広げる）。
ヒットしたらキャッシュエントリの `props` から MapLibre `Popup` を組み立てる:

- `place` をタイトルに、`time` / `depth (km)` / `mag` の定義リスト。
- `time` は生の ISO 値とローカライズ文字列（`new Date(time).toLocaleString()`）の両方を表示。
- `[lon, lat]`（地表）にアンカーし、傾けた地図で点が地下に描かれる分を、参考の `popup.ts` と同じ
  やり方でピクセルの `offset` として補正する（現在のビュー状態から `WebMercatorViewport` を組み、
  `[lon,lat,0]` と `[lon,lat,z]` の投影差を使う）。`map.on('move')` で更新。
- 空の地図クリック（pick なし）または閉じるボタンでポップアップを削除。

### 7. テーマ（ライト／ダーク）

`src/theme.ts` が現在のテーマを保持し、`document.documentElement` に `data-theme="dark"` /
`"light"` を立てる。初期値は「URL ハッシュ（判断8）> `prefers-color-scheme` メディアクエリ」。
`src/ui/themeToggle.ts` が地図右上に切替ボタンを1つ置く。

反映先は3系統:

- **UI**: `style.css` を CSS カスタムプロパティ（`--bg` / `--fg` / `--panel` / `--border` など）で
  組み、`:root` と `:root[data-theme="dark"]` で値を差し替える。凡例・ポップアップ・ページ背景は
  これらの変数のみを参照する。ポップアップは MapLibre の `.maplibregl-popup-content` を変数で上書き。
- **背景ラスタ**: MIERUNE の `mierune_mono` は明色系のみで暗色タイルセットは要件に無い。ダークでは
  ラスタレイヤーの paint を `raster-brightness-max ≈ 0.55`、`raster-contrast ≈ -0.1`、
  `raster-saturation ≈ -0.2` に落として暗くする（`map.setPaintProperty`）。ライトでは既定値へ戻す。
  スタイルを作り直さずに paint 更新だけで切り替えられるので、カメラや deck.gl レイヤーに影響しない。
- **deck.gl の点**: 深さランプ（Spectral）はライト／ダーク共通で判読できるため色は変えない。必要なら
  ダークで不透明度をわずかに上げる程度。
- 代替案: ダーク用に CSS `filter: invert(1) hue-rotate(180deg)` を map コンテナへ掛ける — 却下。
  deck.gl のオーバーレイやポップアップまで反転し、色の意味が壊れる。
- 代替案: 別タイルセット（`mierune_dark` 等）へ切替 — 却下。要件は `mierune_mono` を指定しており、
  背景地図切替は Non-Goal。

### 8. URL ハッシュによる状態の保存

カメラは MapLibre の組み込み `hash: 'map'` に任せる（`#map=z/lat/lng/bearing/pitch`）。名前付きに
することで MapLibre は自分のキーだけを更新し、他のキーを同じハッシュに同居させられる（参考の
`urlState.ts` と同じ前提）。

`src/urlState.ts` がテーマ用のキー（例 `#theme=dark`）を管理する:

- 起動時: `location.hash` を読み、`theme` があればテーマの初期値に使う。
- テーマ変更時: `history.replaceState` でハッシュの `theme` キーだけを書き換える（履歴を増やさない）。
- `map` キーには触れない（MapLibre 管轄）。パースは `&` / `/` 区切りの素朴な実装で足りる。

保存するのはカメラとテーマのみ。deck.gl のキャッシュ内容やポップアップの開閉、深さ誇張係数は
ハッシュに載せない。

### 9. ファイル構成

```
scripts/
  convert.py            # CSV -> GeoJSON
  build_tiles.sh        # GeoJSON -> PMTiles (tippecanoe)
viewer/
  index.html
  package.json          # または root の package.json — tasks で決める
  tsconfig.json
  vite.config.ts
  public/
    earthquake.geojson  # 生成物、git 管理外
    earthquake.pmtiles  # 生成物、git 管理外
  src/
    main.ts             # 配線
    map.ts              # createMap() + MIERUNE スタイル + pmtiles プロトコル + transform シム
    hypocenter3d.ts     # ベクタソース + querySourceFeatures キャッシュ + ScatterplotLayer
    depthColor.ts       # 深さ -> RGB ランプ
    theme.ts            # テーマ状態 + data-theme 属性 + 背景ラスタ paint 切替
    urlState.ts         # ハッシュの theme キー管理（map キーは MapLibre 管轄）
    popup.ts            # pick + ポップアップ + 標高オフセット
    legend.ts           # 静的な凡例 DOM
    ui/themeToggle.ts   # テーマ切替ボタン
    style.css           # CSS カスタムプロパティでライト／ダーク
README.md               # 前提 / install / convert / tiles / dev / build
.gitignore              # viewer/public/earthquake.{geojson,pmtiles}、node_modules、dist
```

## Risks / Trade-offs

- **`tippecanoe` が外部バイナリ** → pip でも npm でも入らない。緩和策: README に Homebrew / apt /
  ビルド手順を明記し、`npm run tiles` は `tippecanoe` 不在時に分かりやすく失敗させる。CI で使う場合は
  別途インストールステップが要る。
- **MVT ジオメトリが2Dのみ** → 深さは `depth` プロパティ経由でしか得られない。converter が `depth` を
  数値プロパティとして必ず出し、tippecanoe が型を保持することを検証する（タスク）。プロパティが
  文字列化された場合に備え、ビューア側で `Number()` してからガードする。
- **`querySourceFeatures` は返る集合がタイルの出入りで変動** → 参考どおり加算キャッシュ（削除しない）で
  明滅を防ぎ、`MAX_POINTS` で上限を切る。現データでは上限に当たらない。
- **MapLibre ↔ deck.gl のバージョン非互換**（参考は MapLibre 6 で `transform.height` クラッシュ）→
  既知の良い組み合わせ（MapLibre v5 最新 + deck.gl v9）を固定し、`exposeTransform` シムをすぐ使える
  状態にしておく。開発サーバがコンソールエラーなしで読み込まれることを検証する。
- **MIERUNE タイルサーバの可用性・利用規約** → 公開デモタイルサーバ。緩和策: 正しいクレジット表示。
  タイル 404 でも背景が空になるだけで点は描画される。
- **深さの誇張が 1:1（メートル）** → 低ズームでは最深点が地球平面のはるか下に来る。定性ビューには
  許容範囲。スケール係数の追加はスタイル変更でありスペックに影響しない。Open Questions 参照。
- **現データが小さい割に構成が重い** → タイル化・キャッシュは135点には過剰だが、ユーザー要件が
  「将来の増加に対応」。GeoJSON 直読みの軽量経路は design 上の代替として残すが、既定経路にはしない。
- **`mierune_mono` に暗色タイルセットが無い** → ダークは raster paint を落として近似する。真っ黒には
  ならず、地物の細部も薄く残る。許容範囲とし、必要なら paint 値を実装レビューで詰める。要件が別
  タイルセットを禁じているわけではないので、後から `mierune_dark` 等を足すこともできる（別変更）。
- **ハッシュのキー競合** → MapLibre の `hash: 'map'` と自前の `theme` キーが同じ `location.hash` を
  共有する。MapLibre は名前付きハッシュでは自キーのみ更新するが、`replaceState` のタイミングが競って
  一方の書き込みが消えることがある。緩和策: `theme` の更新は `map.on('moveend')` と別の
  イベント経路にし、書き込み前に現在のハッシュを読み直してマージする。

## Open Questions

- 深さの鉛直誇張係数: 1:1（メートル）のままか、読みやすさのため倍率（例 ×2〜×3）をかけるか。視覚
  スタイルのみに影響し、スペック・タスク分解には影響しない。既定 1:1、実装レビューで調整。
- ダーク時の背景ラスタ paint の具体値（brightness / contrast / saturation）— 見た目のみ。実装
  レビューで調整。
- ハッシュのテーマキー名（`theme=dark` か `t=1` か等）と区切り記法 — 内部的で後から変えられる。
- tippecanoe の最大ズーム（`-zg` 任せ vs `-z` 明示）。現データでは `-zg` + `--drop-rate=0` で全点保持と
  決まり。将来ポイント数が増えたときのチューニング（最大ズーム、プロパティ削減）は別変更で扱う。
- npm ルートをリポジトリ最上位に置くか `viewer/` 内に置くか — 見た目だけの問題。スキャフォールド時に決める。
