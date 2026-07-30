# Weather Notifier

毎朝決まった時間に、天気・気温・時間帯別降水確率をDiscordへ自動通知するツールです。
固定地点（自宅など）に加えて、期間を指定した一時地点（旅行先など）も設定でき、
その期間だけ追加で天気情報を通知します。

## 特徴

- **APIキー登録不要**: 天気データは [Open-Meteo](https://open-meteo.com/) の無料APIを使用
- **Docker Composeだけで起動**: `docker compose up -d` の1コマンドで常駐稼働
- **期間限定の地点追加**: `config.yaml` に開始日・終了日を指定するだけで、その期間だけ通知対象に追加
- **障害に強い設計**:
  - 天気取得に失敗した地点があっても、他の地点の通知は続行
  - Discord通知の送信失敗時は指数バックオフで自動リトライ

## アーキテクチャ

```mermaid
flowchart LR
    A[スケジューラ<br>毎日 hh:mm に起動] --> B[config.yamlを読み込み<br>今日通知すべき地点を決定]
    B --> C[Open-Meteo API<br>地点ごとに天気取得]
    C --> D[メッセージ整形]
    D --> E[Discord Webhookへ送信<br>失敗時は指数バックオフでリトライ]
```

## セットアップ

### 1. Discord Webhook URLを発行

Discordのチャンネル設定 → 連携サービス → Webhook から発行し、URLを控えておく。

### 2. 環境変数ファイルを作成

```bash
cp .env.example .env
# .env を開いて DISCORD_WEBHOOK_URL を書き換える
```

### 3. 通知したい地点を設定

`config.yaml` を編集する。

```yaml
default_location:
  name: "自宅"
  lat: 35.8617
  lon: 139.6455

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

### 4. 起動

```bash
docker compose up -d --build
```

### 5. 動作確認（即時実行）

スケジュール時刻を待たずに、今すぐ1回だけ通知を送って動作確認したい場合:

```bash
docker compose run --rm -e RUN_ONCE=true weather-notifier
```

ログの確認:

```bash
docker compose logs -f
```

## ディレクトリ構成

```
weather-notifier/
├── app/
│   ├── main.py            # エントリーポイント（スケジューラ）
│   ├── weather_client.py  # Open-Meteo APIクライアント
│   ├── config_loader.py   # config.yaml のパースと地点フィルタリング
│   └── notifier.py        # Discord通知（リトライ機構つき）
├── config.yaml             # 地点・通知時刻の設定
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## 今後の拡張案

- CLIから一時地点を追加/削除できるようにする（`config.yaml` を手動編集不要にする）
- 通知先をDiscordだけでなくLINE/Slackにも対応させ、環境変数で切り替え可能にする
- 天気データ取得のキャッシュ層を追加し、同じ地点への短時間の重複リクエストを削減
- ヘルスチェック用のエンドポイントを追加し、外形監視サービス（UptimeRobot等）から死活監視できるようにする
