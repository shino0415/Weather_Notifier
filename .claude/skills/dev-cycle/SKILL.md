---
name: dev-cycle
description: プランナー→ジェネレーター→性能エバリュエーター→セキュリティエバリュエーターの開発サイクルを、SPEC.mdのタスクが尽きるまで自律的に回す。機能追加のプロンプト（例:「〜という機能を追加したい」）を受け取ったときに使う。実装・評価は自律的に進めるが、デプロイ（gcloud/docker push/register_slash_commands.py実行等）の直前で必ず止まり、ユーザーに実行許可を確認する。
---

このスキルは、`.claude/agents/`にある4つのサブエージェント（`planner` / `generator` / `performance-evaluator` / `security-evaluator`）を、SPEC.md駆動で1サイクルとして回すための手順です。あなた（オーケストレーター）はこの手順に従い、Agentツールで各サブエージェントを`subagent_type`指定で順番に呼び出してください。

## サイクル全体の流れ

```
ユーザーの機能プロンプト
    │
    ▼
[planner]  README.md更新 + SPEC.mdにタスク追加（status: 未着手）
    │
    ▼  ┌─────────────────────────────────────┐
    │  │ SPEC.mdに status:未着手 のタスクがある間ループ │
    ▼  └─────────────────────────────────────┘
[generator]              1タスクだけ実装 → status: 評価待ち
    │
    ▼
[performance-evaluator]  実際に動かして検証
    │
    ├─ 受け入れ条件を満たさない → status: 修正待ち → generatorに差し戻し
    │
    ▼ 満たす（status: セキュリティ評価待ち）
[security-evaluator]     コードをセキュリティレビュー
    │
    ├─ 重大な問題あり → status: 修正待ち → generatorに差し戻し
    │
    ▼ 問題なし（status: 完了）
次の 未着手 タスクへ、なければサイクル終了
    │
    ▼
【必ず人間に確認】デプロイしてよいか質問する
```

## 実行手順

1. **Planner呼び出し**: ユーザーの機能プロンプトをそのまま渡し、`subagent_type: "planner"`でAgentを呼ぶ（フォアグラウンド実行。次のステップがこの結果に依存するため）。完了したらREADME.md/SPEC.mdへの変更点を確認する。

2. **タスクループ**: `SPEC.md`を読み、`status: 未着手`のタスクが残っている間、以下を繰り返す。
   a. `subagent_type: "generator"`でAgentを呼び、「SPEC.mdの次の未着手タスクを1つ実装してください」と伝える。
   b. `subagent_type: "performance-evaluator"`でAgentを呼び、「直近でgeneratorが実装したタスクを検証してください」と伝える。
      - `status: 修正待ち`になった場合は、フィードバック内容を添えて(a)のgeneratorに戻る（同じタスクの修正を依頼する）。
   c. `subagent_type: "security-evaluator"`でAgentを呼び、「直近の変更をセキュリティレビューしてください」と伝える。
      - `status: 修正待ち`になった場合は、フィードバック内容を添えて(a)のgeneratorに戻る。
   d. `status: 完了`になったら、SPEC.mdの次の`未着手`タスクへ進む。
   e. 各サブエージェント呼び出しはフォアグラウンド（`run_in_background: false`）で行う。次のステップが前の結果に依存するため、バックグラウンドで並列に走らせない。

3. **サイクル終了時の報告**: `SPEC.md`の全タスクが`完了`になったら、ユーザーに対して次を要約して報告する:
   - 実装された機能の一覧
   - 性能・セキュリティ両エバリュエーターの主な指摘とその対応状況
   - 変更されたファイル一覧（`git status`/`git diff --stat`）

4. **デプロイは必ずユーザー確認を挟む。** サブエージェントは一切デプロイ系コマンド（`git commit`/`git push`/`docker build`・`push`/`gcloud run *`/`scripts/register_slash_commands.py`の実行）を行わない設計になっている。全タスク完了後、オーケストレーター自身が次のいずれが必要かを判断し、**実行前に必ずAskUserQuestionまたは平文で確認を取ってから**、承認された範囲だけを実行する:
   - git commit / push
   - Cloud Runへのビルド・デプロイ
   - `register_slash_commands.py`の実行（新しいスラッシュコマンドを追加した場合）
   - Discord Developer Portal側の手動設定が必要な場合はその旨をユーザーに案内する（これはツールで実行できないため）

## 注意事項

- 1回のオーケストレーションで暴走的に多数のタスクを生成しないよう、plannerにはユーザーが依頼した範囲のみを仕様化させる。
- 各サブエージェントの最終報告はユーザーに直接は見えないため、サイクルの節目（各タスク完了時、全体終了時）でオーケストレーターが要点をユーザー向けに日本語で要約すること。
- generatorへの差し戻しが5回続けて同じタスクで失敗した場合は、自動修正ループを止めてユーザーに状況を報告し、方針を確認する。
