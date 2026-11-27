# 気象警報・注意報 H3 マップ

気象庁防災情報XMLから、いま発表中の気象警報・注意報を取得し、それがどの H3 セル（Uber H3）にあたるかを Mapbox GL JS の地図上に色分けして表示する HTML ページです。

- 警報・注意報の区域（市町村等＝二次細分区域）と H3 セルの対応は、あらかじめ SQLite（[data/jma_h3.sqlite](data/jma_h3.sqlite)）に作っておきます。区域も H3 もめったに変わらないためです。
- 実行時の判定は H3 セル ID の文字列一致だけです。空間演算も SpatiaLite も要らないので、普通の SQLite や他の DB にそのまま取り込めます。
- 区域の形は、気象庁が公式に配布している「予報区等GISデータ」の Shapefile を使っています。
- ページ側は、最新の XML を取得し、対応表を引いてセルに色を付けるだけです。
- ページを開いたときは長期フィードで全国分を取得し、そのあとは「最新のXMLを取得」ボタンで、短期フィードから新しく出た報だけを取り直して反映します（差分更新）。差分更新で警報・注意報が変わった区域は、枠線で強調します。
- 該当するセルの一覧を CSV にエクスポートできます。
- 令和6年（R06）からの新しい形式の報を使い、警戒レベル（2〜5）で色分けします。

## 構成

| ファイル | 内容 |
|---|---|
| [index.html](index.html) | 地図のページ。ビルド不要で、ブラウザだけで動きます。 |
| [config.example.js](config.example.js) | Mapbox のアクセストークンの設定例。手元では `config.js` にコピーして使います（`config.js` は git の管理対象外）。 |
| [.github/workflows/pages.yml](.github/workflows/pages.yml) | GitHub Pages へのデプロイ。リポジトリのシークレットから `config.js` を作って一緒に公開します。 |
| [data/jma_h3.sqlite](data/jma_h3.sqlite) | 区域 → H3 セルの対応表。デモ用に res 5・6 だけを入れています（約 2.2 MB）。 |
| [scripts/build_h3_mapping.py](scripts/build_h3_mapping.py) | 対応表を作るスクリプト |
| [scripts/build_area_geojsonl.py](scripts/build_area_geojsonl.py) | 区域の境界のタイルセット用に、Shapefile を 1 行 1 区域の GeoJSON に変換するスクリプト |
| [scripts/area_tileset_recipe.json](scripts/area_tileset_recipe.json) | 区域の境界のタイルセットのレシピ（Mapbox MTS） |
| `data/source/` | スクリプトがダウンロードした Shapefile（約 150 MB）と、変換した GeoJSON（約 320 MB）の置き場所（git の管理対象外） |

## 使い方

Mapbox のアクセストークンは [index.html](index.html) には書かず、`config.js` から読み込みます。手元で使うときは、設定例をコピーして、自分の公開トークン（`pk.` で始まるもの）を書き込んでください。

```bash
cp config.example.js config.js
```

地図の読み込みに http(s) が必要なため、ファイルを直接開くのではなく、ローカルサーバ経由で開いてください。

```bash
python3 -m http.server 8000
```

起動したら <http://localhost:8000> を開きます。`config.js` が無いときは、パネルに案内が出て地図は表示されません。

## GitHub Pages での公開

`main` ブランチに push すると、GitHub Actions（[.github/workflows/pages.yml](.github/workflows/pages.yml)）が次のことをして GitHub Pages に公開します。

1. `index.html` と `data/jma_h3.sqlite` だけを `_site/` にまとめます（スクリプトや README は公開しません）。
2. リポジトリのシークレット `MAPBOX_ACCESS_TOKEN` から `config.js` を作ります。シークレットが無い、または `pk.` で始まらない場合は、デプロイせずに失敗します。
3. `_site/` を GitHub Pages にデプロイします。Actions の画面から手動でも実行できます（workflow_dispatch）。

最初に一度だけ、次の設定が必要です。

- **シークレットの登録**：リポジトリの Settings → Secrets and variables → Actions で、`MAPBOX_ACCESS_TOKEN` に公開トークンを登録します。`gh` を使う場合は次のとおりです（実行するとトークンの入力を求められます）。

  ```bash
  gh secret set MAPBOX_ACCESS_TOKEN
  ```

- **Pages の公開元**：Settings → Pages の Source を「GitHub Actions」にします。
- **トークンの URL 制限**：公開したページのトークンは、誰でもページのソースから読めます。シークレットに入れるのは、公開先（`<ユーザー名>.github.io`）に URL を制限した公開トークンにしてください。また、区域の境界のタイルセット（`jtogashi.jma-warning-areas`）は非公開なので、同じ Mapbox アカウントのトークンである必要があります。

シークレットに入れても、トークンが秘密になるわけではありません。リポジトリやコミット履歴にトークンを残さず、公開先ごとに使い分けるための仕組みです。

### 画面の見かた

| 色 | 種別 |
|---|---|
| 黒 | 特別警報（レベル5） |
| 紫 | 危険警報（レベル4） |
| 赤 | 警報（レベル3） |
| 黄 | 注意報（レベル2） |

- **最新のXMLを取得**：短期フィードを確認し、手元より新しい報だけを取り直して色を塗り直します（差分更新）。自動更新はしません。
  - 前回の取得から短期フィードの範囲（直近約 8 時間）より時間が空いていた場合は、取りこぼしを防ぐため、自動で長期フィードから全件を取り直します。
- **長期フィードで全件取り直す**：長期フィードから全国分を取り直します。表示がおかしいと感じたときなどに使います。
- **オレンジの枠線**：直近の差分更新で警報・注意報が変わった区域（新たに出た・変わった・解除された）のセルです。セルをクリックすると、変わる前の警報・注意報も表示されます。全件取り直したときは消えます。
- **CSVにエクスポート**：今の解像度と種類の絞り込みで該当しているセルを CSV で保存します。
- **H3 解像度**：対応表に入っている解像度から選びます（初期値は res 6）。res 7・8 を入れた対応表に差し替えれば、選択肢にも自動で出ます。
- **表示する種類**：チェックした種類だけで色を決めます。種類名の横の数字は、いま発表中の区域数です。
- セルの色は、そのセルに重なる区域のうち、表示中の種類で一番高いレベルで決まります。
- 地図をクリックすると、その場所のセル（青い枠）の ID と、重なっている区域ごとの警報・注意報が表示されます。
- セルの色の下に、境界線を 2 種類表示します。セルの色は、下の線が透けて見えるよう少し薄くしています。
  - 都道府県の境界（濃い青、白い縁取り付き）：ベースマップ（Mapbox Streets）の都道府県境を使っています。ベースマップ本来の灰色の破線は非表示にしています。
  - 二次細分区域（市町村等）の境界（青）：気象庁の区域データから作ったタイルセットです（「[区域の境界のタイルセット](#区域の境界のタイルセット)」を参照）。
- 拡大すると、H3 のセルの枠線が表示されます。
- 地図は Mercator 投影で、表示範囲は日本周辺（東経120〜156度、北緯19〜47度）に制限しています。

### CSV の列

| 列 | 内容 |
|---|---|
| `h3` | H3 セル ID（16進の文字列） |
| `resolution` | H3 の解像度 |
| `max_level` | そのセルで一番高い警戒レベル（2〜5） |
| `phenomena` | 種類（`\|` 区切り） |
| `warnings` | 警報・注意報の名前（`\|` 区切り） |
| `area_codes` / `area_names` | 警報・注意報が出ている区域のコードと名前（`\|` 区切り） |
| `changed_in_last_update` | 重なる区域のどれかが、直近の差分更新で変わった場合は 1、それ以外は 0 |

文字コードは UTF-8（BOM 付き、Excel でそのまま開けます）です。

## H3 対応表

### 作り直し方

区域の見直しがあったときや、別の解像度が必要なときに作り直します。[uv](https://docs.astral.sh/uv/) が必要です（依存ライブラリの `h3` と `pyshp` は自動で入ります）。

```bash
uv run scripts/build_h3_mapping.py
```

何も指定しないと、デモ用の res 5・6 だけを作ります。解像度を指定する場合：

```bash
uv run scripts/build_h3_mapping.py --res 5 6 7 8
```

- 初回は気象庁の Shapefile（約 150 MB）を `data/source/` にダウンロードします。2 回目以降はそれを使います。
- 区域データが更新されたときは、スクリプトの `GIS_URL` を新しい zip の URL に書き換えて実行します。手元の zip を使う場合は `--zip` で指定します。
- 出力先は `--out` で変えられます。デモ用とは別に、本番用の対応表を作るときに使ってください。

### 対応の付け方

区域ごとに、区域に**少しでも重なる** H3 セルをすべて求めています。

```python
shape = h3.geo_to_h3shape(geometry)
cells = h3.h3shape_to_cells_experimental(shape, res, contain="overlap")
```

- 境目のセルは複数の区域に対応します（多対多）。どれか 1 つの区域でも警報・注意報が出ていれば、そのセルは該当とみなします。取りこぼしが無いかわり、境界からセル 1 個分ほど広めに出ます。
- セルの中心で判定する方式（`h3.h3shape_to_cells`）は使っていません。海岸近くで中心が海上にあるセルや、セルより小さい島がどの区域にも入らなくなるためです。
- `h3shape_to_cells_experimental` は h3 側で「実験的」とされている関数です。将来変わる可能性があるため、h3 のバージョンを 4.x に固定しています。
- Shapefile には座標系の定義（.prj）が付いていません。気象庁の GIS データは JGD2011 の経緯度なので、WGS84 とみなしています（差は 1 m 未満）。
- 区域コードが空のポリゴン（16 件）は、どの警報区域にも属さないので除外しています。

### 規模とファイルサイズ

1,805 区域すべてについて、解像度ごとに作ったときの値です（h3 4.5.1、2026-02-26 版の区域データ）。ファイルサイズは、その解像度だけを入れた SQLite のサイズです。

| res | セル数 | 区域とセルの組 | ファイルサイズ |
|---|---|---|---|
| 5 | 2,362 | 8,030 | 0.6 MB |
| 6 | 13,830 | 26,449 | 1.8 MB |
| 7 | 88,613 | 121,129 | 7.5 MB |
| 8 | 594,127 | 682,467 | 41.3 MB |

- res 5・6（デモ用、今の [data/jma_h3.sqlite](data/jma_h3.sqlite)）：2.2 MB
- res 5〜8 をすべて入れた場合：50.7 MB（作成時間は 8 コア並列で約 30 秒）

解像度を 1 つ上げるごとに、ファイルサイズはおよそ 3〜6 倍になります（細かい解像度ほど 7 倍に近づきます）。res 8 を入れた対応表はページを開くたびに丸ごと読み込むことになるので、ブラウザで使う場合は注意してください（手元の環境では、res 5〜8 入りでも読み込み約 0.3 秒、res 8 の塗り直し約 1 秒で動きました）。

### テーブル定義

```sql
-- 作成情報（作成日時、h3 のバージョン、解像度、対応の付け方、元データの URL）
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

-- 警報・注意報の区域（市町村等、7 桁のコード）
CREATE TABLE areas (
  code        TEXT PRIMARY KEY,
  name        TEXT NOT NULL,  -- 例: 港区
  region_name TEXT NOT NULL   -- 例: 東京都港区
);

-- 区域と H3 セルの対応（多対多）
CREATE TABLE area_cells (
  area_code  TEXT    NOT NULL REFERENCES areas(code),
  resolution INTEGER NOT NULL,
  h3         TEXT    NOT NULL,  -- 例: 862e08b07ffffff
  PRIMARY KEY (resolution, h3, area_code)
) WITHOUT ROWID;
CREATE INDEX area_cells_by_area ON area_cells (resolution, area_code);
```

H3 のセル ID は文字列で持っています。整数で持つと、ブラウザ（JavaScript）で読んだときに桁が落ちるためです。

ほかのシステムから使う場合の例：

```sql
-- 警報が出ている区域のセルを引く
SELECT DISTINCT h3 FROM area_cells
WHERE resolution = 6 AND area_code IN ('0520100', '0543400');

-- 手持ちのセルから区域を引く
SELECT area_code FROM area_cells
WHERE resolution = 6 AND h3 = '862e08b07ffffff';
```

加盟店などの手持ちのセルと突き合わせるときは、対応表に無いセルが無いかを先に確認してください。区域のポリゴンに掛からない海上や埋立地のセルは、対応表に入りません。

## 区域の境界のタイルセット

地図に表示している二次細分区域の境界線は、Mapbox Tiling Service（MTS）で作ったベクタータイルセットです。Shapefile は大きく（GeoJSON にすると約 320 MB）、ブラウザで直接読むのは現実的でないためです。

| 項目 | 値 |
|---|---|
| タイルセット ID | `jtogashi.jma-warning-areas`（非公開。同じアカウントの公開トークンで表示できます） |
| タイルセットソース | `mapbox://tileset-source/jtogashi/jma-warning-areas` |
| ソースレイヤー名 | `areas` |
| 属性 | `code`（区域コード 7 桁）、`name`、`region_name` |
| ズーム範囲 | 3〜10（それより拡大したときは、ズーム 10 のタイルを拡大して表示） |

MTS のタイルセットソースは 1 行 1 地物の GeoJSON しか受け付けないため、Shapefile を変換してからアップロードしています。作り直す手順は次のとおりです（`MAPBOX_ACCESS_TOKEN` に、`tilesets:write` などの権限を持つ secret トークンが必要です）。

```bash
uv run scripts/build_area_geojsonl.py
```

```bash
mapbox tilesets-cli upload-source --replace jtogashi jma-warning-areas data/source/jma_warning_areas.geojsonl
```

```bash
mapbox tilesets-cli publish jtogashi.jma-warning-areas
```

初めて作るときは、`publish` の前に次でタイルセットを作ります。

```bash
mapbox tilesets-cli create jtogashi.jma-warning-areas --recipe scripts/area_tileset_recipe.json --name "JMA warning areas - municipality level" --privacy private
```

別のアカウントで使う場合は、レシピの中のソース URL と、[index.html](index.html) の `AREA_TILESET_URL` をそのアカウントのものに書き換えてください。MTS は、処理と保管の量が無料枠を超えると課金されます。

## データの出典

### 気象警報・注意報：気象庁防災情報XML

- 公式サイト（仕様・解説）：<https://xml.kishou.go.jp/>
- 取得元のフィード（Atom、「随時」）：

  | フィード | URL | 範囲 | サイズ | 使い方 |
  |---|---|---|---|---|
  | 長期 | <https://www.data.jma.go.jp/developer/xml/feed/extra_l.xml> | 約 1 週間 | 約 3.7 MB | 起動時と「全件取り直す」で全国分を取得 |
  | 短期 | <https://www.data.jma.go.jp/developer/xml/feed/extra.xml> | 直近約 8 時間 | 約 0.3 MB | 「最新のXMLを取得」で差分更新 |

  範囲とサイズは 2026-11-27 時点の実測です。
- 使っている報（タイトルが「気象警報・注意報（Ｒ０６）」で始まるもの）：

  | 報の番号 | 内容 |
  |---|---|
  | VPWW55 | 大雨 |
  | VPWW56 | 土砂災害 |
  | VPWW58 | 暴風（強風・風雪を含む） |
  | VPWW59 | 波浪 |
  | VPWW60 | 大雪 |
  | VPWW61 | その他注意報（雷、濃霧、乾燥など） |

  高潮などそのほかの報も、タイトルが同じ形式であれば自動で取り込みます。
- 従来形式の「気象特別警報・警報・注意報」（VPWW53）と「気象警報・注意報（Ｈ２７）」（VPWW54）は使っていません。

### 区域の形：気象庁 予報区等GISデータ

- 配布ページ：<https://www.data.jma.go.jp/developer/gis.html>
- 使っているデータ：「市町村等（気象警報等）」 <https://www.data.jma.go.jp/developer/gis/20260226_AreaInformationCity_weather_GIS.zip>
  - 属性：`regioncode`（区域コード 7 桁）、`regionname`、`name`、`namekana`（文字コードは UTF-8）
- H3 対応表と、区域の境界のタイルセットを作るときに使っています。ページはこの Shapefile を直接は読み込みません。

### H3

- Uber H3：<https://h3geo.org/>
- 対応表の作成に h3-py と pyshp、ページでの形の計算に h3-js を使っています。

### ベースマップ：Mapbox

- スタイル：`mapbox://styles/mapbox/light-v11`（ラベルは日本語表示）
- 都道府県の境界：Mapbox Streets の `admin` レイヤー（`admin_level = 1`、日本の世界観 `worldview = JP`）を、色を付けて描き直しています。気象庁の区域データとは出典が違うため、海岸付近などで二次細分区域の線とわずかにずれることがあります。
- © Mapbox © OpenStreetMap contributors

### 利用条件

- 気象庁のデータは、気象庁ホームページの利用規約（<https://www.jma.go.jp/jma/kishou/info/coment.html>）に従って利用してください。公開・再配布するときは、「出典：気象庁ホームページ」などの出典の表示が必要です。H3 対応表も気象庁の区域データを加工したものなので、同じく出典の表示が必要です。
- Mapbox の地図は、Mapbox の利用規約に従い、地図上の帰属表示を消さずに利用してください。

## しくみ

1. ページを開くと、SQLite の対応表を [sql.js](https://sql.js.org/) で読み込みます。解像度ごとの「セル → 区域」の対応は、初めて使うときに 1 回だけ取り出してメモリに置きます。
2. 長期フィードから R06 形式の報を探し、「報の番号 × 発表官署」ごとに最新の 1 件を選んで取得します。
   - R06 形式の報は、1 報に「その官署・その種類」の現在の発表状況がすべて入っています。そのため、差分更新では、短期フィードで手元より新しい報が出ている「報の番号 × 発表官署」だけを取り直して置き換えれば済みます。
   - 差分更新の前後で、置き換えた報に含まれる区域の警報・注意報の名前（発表・継続などの状態は除く）を比べ、変わった区域を強調表示します。
3. 各報の `Body` の `Warning type="気象警報・注意報（市町村等）"` を読み、「解除」「発表警報・注意報はなし」以外のものを区域コードごとにまとめます。
4. 名前からレベルと種類を判定します。
   - レベル：名前の末尾で判定します（特別警報→5、危険警報→4、警報→3、注意報→2）。
   - 種類：「レベル２」などの頭と、特別警報・危険警報・警報・注意報の末尾を取り除いた残りで判定します（例：「レベル４土砂災害危険警報」→「土砂災害」）。
5. 区域コードからセルを引き（文字列一致のみ）、レベルごとにセルをまとめて描きます。
   - まとめるときは、h3-js の `cellsToMultiPolygon` でセルの外形を正確に合成しています。res 8 で約 36 万セルでも数百個のポリゴンになります。
   - 親セル（大きな六角形）にまとめる方法（`compactCells`）は使っていません。H3 の親セルは子セル 7 個の範囲とぴったり一致しないため、境目でセルが抜けたりはみ出したりするからです。

気象庁のフィードと XML は CORS が許可されているので、ブラウザから直接取得しています。

## 注意点

- このページは参考表示用です。防災上の判断には、気象庁の発表を直接確認してください。
- 境目のセルは隣の区域の警報・注意報でも該当になります。そのため、実際の発表範囲より少し広めに出ます。
- 長期フィードには約1週間分しか入っていないため、ある種類の報がその期間に一度も出ていない官署は、その種類の報が取れません。その場合は、その種類で発表中のものは無いとみなしています。
- 指定河川の氾濫に関する情報（氾濫危険警報・氾濫特別警報など）は、別の報なので対象外です。
- Mapbox のアクセストークンは `config.js` に書きます（手元では自分で作成、GitHub Pages ではシークレットから自動で作成）。どちらの場合も、使う場所の URL に制限した公開トークンを使ってください。
