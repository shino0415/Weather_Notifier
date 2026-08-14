# Weather Notifier

[![Test](https://github.com/shino0415/Weather_Notifier/actions/workflows/test.yml/badge.svg)](https://github.com/shino0415/Weather_Notifier/actions/workflows/test.yml)

毎朝決まった時間に、天気・気温・時間帯別降水確率をDiscordへ自動通知するツールです。
固定地点（自宅など）に加えて、期間を指定した一時地点（旅行先など）も設定でき、
その期間だけ追加で天気情報を通知します。一時地点はDiscordのスラッシュコマンド
（`/travel add` `/travel remove` `/travel list`）から追加・削除でき、その場で
天気を確認したいときは `/weather` で今すぐ取得できます。コマンド一覧は `/help` で確認でき、
`/travel add` の日付にどんな形式で入力すればよいかも `/help` を見ればすぐ分かります。

## 特徴

- **APIキー登録不要**: 天気データ・地名の緯度経度変換は [Open-Meteo](https://open-meteo.com/) の無料APIを使用
- **Docker Composeだけで常駐稼働**: 毎日の自動通知は `docker compose up -d` の1コマンドで起動
- **Discordスラッシュコマンド対応**: `/weather`（今すぐ天気を確認）、`/travel add/remove/list`（一時地点の管理）、`/help`（コマンド一覧と、日付の入力形式の案内を表示）
- **本人限定**: スラッシュコマンドは`DISCORD_OWNER_ID`で指定した本人以外は実行不可
- **障害に強い設計**:
  - 天気取得に失敗した地点があっても、他の地点の通知は続行
  - Discord通知の送信失敗時は指数バックオフで自動リトライ
  - Discordの3秒応答タイムアウトに対して、Cloud Tasksへの委譲でdeferred応答＋非同期処理

## アーキテクチャ

このプロジェクトは2つの独立した仕組みで構成されています。

### 1. 毎日の自動通知（バッチ）

`docker compose up -d` で常駐するコンテナが、`config.yaml`の`notify.hour/minute`に
指定した時刻（JST）に1回、天気を取得してDiscord Webhookへ送信します。

```mermaid
flowchart LR
    A["スケジューラ<br>毎日 hh:mm(JST) に起動"] --> B["今日通知すべき地点を決定<br>config.yaml + GCS一時地点"]
    B --> C["Open-Meteo API<br>地点ごとに天気取得"]
    C --> D["メッセージ整形"]
    D --> E["Discord Webhookへ送信<br>失敗時は指数バックオフでリトライ"]
```

### 2. Discordスラッシュコマンド（Cloud Run）

`/weather` `/travel add/remove/list` `/help` は、Discordの3秒応答制限を回避するため
2つのCloud Runサービスに分けて処理します。

```mermaid
flowchart LR
    U[Discordユーザー] -->|"/weather, /travel, /help..."| A["Service A: interactions_server<br>公開・認証なし<br>署名検証 + 本人IDチェックのみ"]
    A -->|deferred応答を即返す| U
    A -->|コマンドをキューへ投入| Q[("Cloud Tasks<br>キュー")]
    Q -->|OIDCトークン付きで呼び出し| B["Service B: task_worker<br>IAM認証必須<br>Cloud Tasksからのみ許可"]
    B --> G[("Cloud Storage<br>一時地点JSON")]
    B --> W["Open-Meteo API"]
    B -->|結果でフォローアップ編集| U
```

- **Service A** (`app/interactions_server.py`): Discordからのwebhookを受け、Ed25519署名検証と
  `DISCORD_OWNER_ID`との一致チェックのみ行い、実処理はCloud Tasksに委譲してdeferred応答を返す。
- **Service B** (`app/task_worker.py`): Cloud TasksからIAM認証（OIDCトークン）経由でのみ呼び出され、
  実際のgeocoding・天気取得・GCS読み書きを行い、結果をDiscordの元メッセージにフォローアップする。
- 一時地点データは `GCS_BUCKET_NAME` で指定したCloud StorageバケットにJSONとして保存される
  （単一オーナー・低頻度更新の前提で排他制御は行わず全件上書き）。

## セットアップ

### 1. 毎日の自動通知（ローカル/常駐サーバー）

#### 1-1. Discord Webhook URLを発行

Discordのチャンネル設定 → 連携サービス → Webhook から発行し、URLを控えておく。

#### 1-2. 環境変数ファイルを作成

```bash
cp .env.example .env
# .env を開いて DISCORD_WEBHOOK_URL を書き換える
```

#### 1-3. 通知したい地点を設定

`config.yaml` を編集する。

```yaml
default_location:
  name: "自宅"
  lat: 35.8617
  lon: 139.6455

# GCS_BUCKET_NAME未設定時のみ使われるローカル開発用フォールバック。
# 本番運用ではDiscordの /travel add で追加した地点がGCSに保存され、そちらが優先される。
temporary_locations:
  - name: "旅行先"
    lat: 34.6937
    lon: 135.5023
    start_date: "2026-08-10"
    end_date: "2026-08-15"

notify:
  hour: 7
  minute: 0
```

#### 1-4. 起動

```bash
docker compose up -d --build
```

#### 1-5. 動作確認（即時実行）

スケジュール時刻を待たずに、今すぐ1回だけ通知を送って動作確認したい場合:

```bash
docker compose run --rm -e RUN_ONCE=true weather-notifier
```

ログの確認:

```bash
docker compose logs -f
```

### 2. Discordスラッシュコマンド（Cloud Run、任意）

`/weather` `/travel` `/help` を使いたい場合のみ必要な手順。`docker-compose.yml`はバッチ通知用
コンテナのみを起動するため、この部分は別途Cloud Runへデプロイする。

#### 2-1. Discord Developer Portalでアプリ設定

- Application ID・Public Keyを控える（`DISCORD_APPLICATION_ID` / `DISCORD_PUBLIC_KEY`）
- BotタブでトークンとGuild IDを控える（コマンド登録専用。`DISCORD_BOT_TOKEN` / `DISCORD_GUILD_ID`）
- 自分のDiscordユーザーID（開発者モードでコピー）を`DISCORD_OWNER_ID`に設定

#### 2-2. GCP側の準備

- 一時地点保存用のCloud Storageバケットを作成 → `GCS_BUCKET_NAME`
- Cloud Tasksキューを作成 → `CLOUD_TASKS_QUEUE` / `CLOUD_TASKS_LOCATION`
- Cloud TasksがService Bを呼び出すためのサービスアカウントを作成 → `CLOUD_TASKS_INVOKER_SA`

#### 2-3. Cloud Runへ2サービスをデプロイ

`Dockerfile.web`を共通イメージとして使い、環境変数`APP_MODULE`で起動するアプリを切り替える。

```bash
# 共通イメージをビルド
docker build -f Dockerfile.web -t weather-notifier-web .

# Service B（task_worker）: 認証必須（--no-allow-unauthenticated）でデプロイ
gcloud run deploy weather-interactions-worker \
  --image weather-notifier-web \
  --set-env-vars APP_MODULE=task_worker:app \
  --no-allow-unauthenticated

# Service A（interactions_server）: 公開エンドポイントとしてデプロイ
# WORKER_URLにはService Bのデプロイ後URLを設定する
gcloud run deploy weather-interactions-server \
  --image weather-notifier-web \
  --set-env-vars APP_MODULE=interactions_server:app,WORKER_URL=<Service BのURL>/... \
  --allow-unauthenticated
```

環境変数は`.env.example`の「Discordスラッシュコマンド関連」「Cloud Tasks関連」セクションを参照。

#### 2-4. スラッシュコマンドを登録

ローカルから一度だけ実行する（Cloud Runにはデプロイしない）。

```bash
DISCORD_BOT_TOKEN=... DISCORD_APPLICATION_ID=... DISCORD_GUILD_ID=... \
  python scripts/register_slash_commands.py
```

#### 2-5. Discord側にInteractions Endpoint URLを設定

Developer PortalのGeneral InformationでService AのURL + `/interactions` を
「INTERACTIONS ENDPOINT URL」に設定する。

## テスト

外部API呼び出し（Open-Meteo・Discord・GCS）をすべてモックした pytest によるユニットテストを用意しています。
地点フィルタリングの日付境界、天気/位置情報APIのレスポンス異常系、Discord署名検証、
`/travel add|remove|list` の入力バリデーションなど、コアロジックを対象にしています。

```bash
pip install -r requirements-dev.txt
pytest
```

push・PR時にGitHub Actions（`.github/workflows/test.yml`）で自動実行されます。

## ディレクトリ構成

```
weather-notifier/
├── app/
│   ├── main.py               # バッチ通知のエントリーポイント（スケジューラ）
│   ├── weather_service.py    # 今日の対象地点解決・天気メッセージ組み立て（main.py / commands.py共通）
│   ├── commands.py           # /weather, /travel, /help の実処理（task_worker から呼ばれる）
│   ├── config_loader.py      # config.yaml のパースと地点フィルタリング（JST基準）
│   ├── weather_client.py     # Open-Meteo 天気APIクライアント
│   ├── geocoding.py          # Open-Meteo Geocoding APIクライアント（地名→緯度経度）
│   ├── notifier.py           # Discord Webhook通知（リトライ機構つき）
│   ├── discord_client.py     # Discord Interactionsのフォローアップ送信
│   ├── discord_verify.py     # Discord Interactionsの署名検証（Ed25519）
│   ├── interactions_server.py # Service A: Discord Interactionsエンドポイント（公開・認証なし）
│   ├── task_worker.py        # Service B: コマンド実処理ワーカー（IAM認証必須）
│   ├── tasks_client.py       # Cloud Tasksへのタスク投入
│   └── storage.py            # 一時地点データのGCS読み書き
├── scripts/
│   └── register_slash_commands.py  # スラッシュコマンド登録（ローカルで一度だけ実行）
├── tests/                      # pytestによるユニットテスト（外部API呼び出しはモック）
├── .github/workflows/test.yml  # push・PR時にpytestを自動実行するCI
├── config.yaml                # 地点・通知時刻の設定
├── Dockerfile                  # バッチ通知（main.py）用
├── Dockerfile.web              # Service A/B（Cloud Run）共通
├── docker-compose.yml          # バッチ通知の常駐起動用
├── requirements.txt
├── requirements-dev.txt        # テスト実行用（requirements.txt + pytest）
└── .env.example
```
