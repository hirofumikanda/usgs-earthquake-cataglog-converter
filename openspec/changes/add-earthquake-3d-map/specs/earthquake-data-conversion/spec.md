## Purpose

USGS の M7.0 以上の地震 CSV カタログを、3Dマップビューアが読み込める GeoJSON 点 FeatureCollection、
およびそれを元にしたベクタタイル（PMTiles）に変換する方法を定義する。プロパティ対応、座標順、
不正な行の扱い、タイル生成パラメータを含む。

## ADDED Requirements

### Requirement: CSV から GeoJSON への変換

システムは、`data/earthquake.csv` にある USGS の地震 CSV を読み込み、設定可能な出力パス
（既定: ビューアの静的アセットディレクトリ）へ GeoJSON `FeatureCollection` を書き出す
コマンドラインスクリプトを提供しなければならない（SHALL）。

このスクリプトは Python 3 標準ライブラリのみに依存しなければならない（SHALL）。

#### Scenario: カタログ全体を変換する

- **WHEN** スクリプトを既定の入力・出力パスで実行する
- **THEN** 妥当な GeoJSON `FeatureCollection` が書き出される
- **AND** feature の数は、`latitude` / `longitude` / `depth` を数値として解釈できた CSV データ行の
  数と一致する
- **AND** プロセスは終了コード 0 で終わり、入力行数と出力 feature 数を表示する

#### Scenario: 出力が妥当な GeoJSON である

- **WHEN** 出力ファイルを JSON としてパースする
- **THEN** 最上位オブジェクトは `"type": "FeatureCollection"` と `"features"` 配列を持つ
- **AND** すべての feature が `"type": "Feature"`、タイプ `"Point"` の `"geometry"`、`"properties"`
  オブジェクトを持つ

### Requirement: ジオメトリの構築

各 feature のジオメトリは、座標を `[longitude, latitude, elevation]` の順に持つ GeoJSON `Point`
でなければならない（SHALL）。ここで `elevation` は震源の深さをメートルで表した値の符号を反転した値
（`depth`（km）× −1000）であり、震源が地表より下に配置されるようにする。

#### Scenario: 座標順と深さの符号

- **WHEN** CSV 行が `latitude = -8.31`、`longitude = 121.35`、`depth = 10` を持つ
- **THEN** feature のジオメトリ座標は `[121.35, -8.31, -10000]` になる

#### Scenario: 深発地震

- **WHEN** CSV 行が `depth = 670.81` を持つ
- **THEN** feature の3番目の座標は `-670810` になる

### Requirement: プロパティの対応付け

各 feature の `properties` には、少なくともビューアのポップアップが必要とするフィールド
（`place`、`time`、`depth`、`mag`）を、対応する CSV 列から引き継いで含めなければならない（SHALL）。
`depth` と `mag` は数値、`place` と `time` は文字列でなければならない（SHALL）。`time` は元の
ISO 8601 UTC タイムスタンプをそのまま保持しなければならない（SHALL）。変換処理は補助フィールド
（例: `id`、`magType`）を追加で引き継いでもよい（MAY）が、上記4つの必須フィールドを欠落させては
ならない（SHALL NOT）。

#### Scenario: 必須プロパティが存在する

- **WHEN** 任意の feature を確認する
- **THEN** `properties.place`、`properties.time`、`properties.depth`、`properties.mag` がすべて存在する
- **AND** `properties.depth` と `properties.mag` は JSON の数値である
- **AND** `properties.time` は CSV の `time` 列の値そのままである

### Requirement: 不正な行の扱い

システムは、`latitude` / `longitude` / `depth` を数値として解釈できない CSV 行を、処理を中断せずに
スキップしなければならない（SHALL）。スキップした行は、場所を特定できる十分な情報（例: 行番号）を
付けて標準エラー出力に報告しなければならない（SHALL）。

#### Scenario: 座標が空の行

- **WHEN** CSV 行の `depth` フィールドが空である
- **THEN** その行は出力から除外される
- **AND** その行を特定できる警告が標準エラー出力に書き出される
- **AND** 正常な行はすべて変換され、終了コードは 0 である

### Requirement: ベクタタイルの生成

システムは、変換後の GeoJSON からベクタタイルを生成する手段を提供しなければならない（SHALL）。
出力は単一ファイルの PMTiles とし、設定可能な出力パス（既定: ビューアの静的アセットディレクトリ）へ
書き出さなければならない（SHALL）。生成は `tippecanoe` に依存してよい（MAY）が、その前提と実行方法を
プロジェクトのドキュメントに記載しなければならない（SHALL）。

タイル生成は、GeoJSON の各 feature に対応するタイル feature を、対象ズーム範囲の全体にわたって1つ
生成しなければならない（SHALL）。低ズームでの密度ベースの間引き（tippecanoe の drop-rate 等）を
無効化し（`--drop-rate=0` 相当）、点を欠落させてはならない（SHALL NOT）。タイルあたりのサイズ・
地物数の上限も、点を落とす形で作用させてはならない（SHALL NOT、`--no-tile-size-limit` /
`--no-feature-limit` 相当）。

#### Scenario: PMTiles を生成する

- **WHEN** 変換後の GeoJSON を入力にタイル生成コマンドを実行する
- **THEN** 指定した出力パスに単一の `.pmtiles` ファイルが書き出される
- **AND** そのファイルは PMTiles として妥当で、点ジオメトリを含む1つのソースレイヤーを持つ
- **AND** 対象ズーム範囲の全タイルに含まれる一意な地物の数が、入力 GeoJSON の feature 数と一致する

#### Scenario: 最小ズームでも点が間引かれない

- **WHEN** 生成された PMTiles の最小ズームのタイル群を確認する
- **THEN** それらのタイルに含まれる一意な地物の数が、入力 GeoJSON の feature 数と一致する
- **AND** どのズームレベルでも drop-rate による地物の欠落が発生していない

#### Scenario: タイル feature がポップアップ用プロパティを保持する

- **WHEN** 生成された PMTiles の任意のタイル feature を確認する
- **THEN** `place`、`time`、`depth`、`mag` のプロパティが保持されている
- **AND** `depth` と `mag` は数値型として読み出せる（ビューアが深さから鉛直位置を計算できる）

#### Scenario: 深さはジオメトリではなく属性で運ばれる

- **WHEN** タイル feature のジオメトリを確認する
- **THEN** ジオメトリは2Dの点であり、深さは `depth` プロパティからのみ得られる
