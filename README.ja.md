# sdlc-builder — Claude Code 向け SDLC フレームワークプラグイン

[English](README.md) | [Tiếng Việt](README.vi.md) | **日本語**

ソフトウェア開発プロセスを、独立した 3 つの軸で構築・運用するプラグインです。
**開発手法**(Agile / Waterfall / V-Model)× **プロジェクト種別**(greenfield / feature / maintenance / migration)× **スタック**(自動検出)。

**利用ガイド / トレーニング: [USER-GUIDE.ja.md](USER-GUIDE.ja.md)**(プロジェクト内でプロセスを確認するには `/sdlc-builder:status flow`)。既存コードがあるプロジェクト: **[ADOPT-GUIDE.ja.md](ADOPT-GUIDE.ja.md)**。

## インストール

> **本プラグインのインストール、使用、改変、または本プラグインを基にした開発には、事前の許可が必要です。** 本プラグインはオープンソースソフトウェアではありません。許可の申請方法: [LICENSE](LICENSE) 第 4 項。

必要環境: Claude Code、`git`、フック用の Python 3.8 以上(`python3` コマンドに PATH が通っていること)。PyYAML は任意です。

Claude Code 内で:

```
/plugin marketplace add AnhTuanHoang/meomeo-builder
/plugin install sdlc-builder@meomeo-builder
```

またはターミナルから。`--scope project` はプロジェクトの `.claude/settings.json` に書き込みます(推奨。他のプロジェクトのコンテキストを消費しません):

```bash
claude plugin marketplace add AnhTuanHoang/meomeo-builder
claude plugin install sdlc-builder@meomeo-builder --scope project
```

Claude Code を再起動し、プロジェクトを開いて `/sdlc-builder:init` を実行します。

`meomeo-builder` はマーケットプレイス(リポジトリ)名、`sdlc-builder` はプラグイン名です。コマンドはすべて `/sdlc-builder:<名前>` の形式です。

### チームへの導入

`/sdlc-builder:init` は以下の設定をプロジェクトの `.claude/settings.json` に書き込みます。このファイルをコミットすると、メンバーがプロジェクトを開いたときに Claude Code がプラグインのインストールを促します。`init` を使わない場合は手動で追加してください:

```json
{
  "extraKnownMarketplaces": {
    "meomeo-builder": {
      "source": { "source": "github", "repo": "AnhTuanHoang/meomeo-builder" }
    }
  },
  "enabledPlugins": {
    "sdlc-builder@meomeo-builder": true
  }
}
```

### 更新 / アンインストール

```bash
claude plugin marketplace update meomeo-builder
claude plugin update sdlc-builder@meomeo-builder      # プロジェクトスコープでインストールした場合は --scope project を追加
claude plugin uninstall sdlc-builder@meomeo-builder   # 同上
```

更新後は Claude Code を再起動してください。

## 構成

```
.claude-plugin/
  plugin.json            # プラグインのマニフェスト
  marketplace.json       # マーケットプレイス(GitHub からインストール)
skills/                  # 1 スキル = 1 ディレクトリ <名前>/SKILL.md
  # コマンド(ユーザーが /sdlc-builder:<名前> で呼び出す)
  init/                  # ディレクトリ構成、profile、config、state、memory、CLAUDE.md、settings
  plan/  design/ (+ ui.md)  qa/  implement/  test/  review/  release/  status/  pm/  create-flow/  add-command/
  memory/                # SSOT decisions.md / patterns.md(キーワードでも自動起動)
  # 内部用(メニューには非表示)— 1 スキル。各部分は必要時に読む参照ファイル
  sdlc-core/             # SKILL.md(コアルール)+ state.md, gates.md, stack-detect.md, stacks.md,
                         # codebase-analysis.md, traceability.md, doc-writing.md
agents/                  # ✅ サブエージェント 9 個 — <名前>.md 1 ファイル = 1 エージェント
hooks/hooks.json         # ✅ 共通フック: ベースラインのロック、読み取り専用エージェント、機密ファイルのブロック、コンテキスト、ヘルスチェック + 自動修正
scripts/                 # ✅ フック用 Python スクリプト(標準ライブラリのみ)+ test_hooks.py; md2xlsx.py(エクスポート、openpyxl が必要)
output-styles/           # <名前>.md 1 ファイル = 1 出力スタイル
templates/               # ✅ テンプレート 30 個: requirements/ design/ test/ review/ release/ iteration/ common/ pm/ — 対応表: skills/sdlc-core/doc-writing.md
flows/                   # ✅ コマンドの手順(YAML): init, adopt, plan, design, qa, implement, test, security — スキーマ: flows/README.md; プロジェクト側の上書き / 追加は .sdlc/flows/
workflows/               # (予約)Claude Code の Workflow スクリプト .js — 未使用
methodologies/           # ✅ フェーズとゲート: v-model.yaml, waterfall.yaml, hybrid.yaml, agile.yaml
project-types/           # ✅ プロジェクト種別ごとのフェーズ / 基準の上書き: feature, maintenance, migration, mvp(greenfield = 上書きなし; mvp = design + qa を省略)
```

注意: `agents/` と `output-styles/` では **すべての `.md` ファイルが読み込まれます**。README を置かないでください。

### 予定している内容

| ディレクトリ | 内容 | 利用元 |
|---|---|---|
| `skills/` | `plan`, `design`, `qa`, `implement`, `test`, `review`, `release`, `status`, `pm` | ユーザーが `/sdlc-builder:*` で呼び出す |
| `agents/` | `requirements-analyst`(要件分析)、`designer`、`qa-engineer`(テスト設計)、`implementer`(タスクごとに独立したコンテキストで実装)、`tester`(テスト実行、結果記入)、`reviewer`(読み取り専用)、`release-manager` | 対応するスキルがエージェントに作業を割り当てる |
| `hooks/` | `SessionStart`: 現在のフェーズを読み込む; `Stop`: 状態 / ゲートの更新を促す; `PreToolUse`: 承認済み(ベースライン)文書をフェーズ外の変更から保護する | 自動 |
| `output-styles/` | `sdlc-docs`: 正式文書の文体(vi/ja/en)、表、章番号; `sdlc-report`: 簡潔な進捗報告 | ユーザーが `/output-style` で選択 |
| `templates/` | `requirements/`(SRS、要件定義書)、`design/`(基本設計、詳細設計、ADR)、`test/`(テスト計画、テストケース、テスト報告書)、`release/`(リリースノート、デプロイチェックリスト)、`review/`(フェーズ別レビューチェックリスト) | 各スキル |
| `workflows/` | `review-parallel`: 1 つの成果物を複数の観点で並列レビュー; `implement-batch`: 独立した複数タスクを並列実装 | 大きな作業時の `review`, `implement` |
| `methodologies/` | フェーズ一覧、各フェーズの入力/出力、ゲート、設計↔テストの対応(V-Model)。プロジェクト独自の定義: `.sdlc/methodologies/<名前>.yaml` + `base:`([gates.md](skills/sdlc-core/gates.md#methodology-của-dự-án)) | 全スキル、`status` |
| `project-types/` | プロジェクト種別ごとの省略する / 省略可能なフェーズ、追加 / 置換する基準。開発手法の上に適用 | ゲート、`review`、`status` |

## 開発時の動作確認

```bash
claude plugin validate .
python3 scripts/test_hooks.py      # フックのテスト
python3 scripts/test_flows.py      # flows/*.yaml のチェック
python3 scripts/test_flows.py --project <プロジェクト>   # プロジェクト独自の開発手法、フロー、コマンド
python3 scripts/gate_check.py [フェーズ] --root <プロジェクト>  # フェーズの決定的ゲート
python3 scripts/trace_check.py check --root <プロジェクト> # トレーサビリティの欠落
python3 scripts/junit_report.py run --root <プロジェクト>     # 実際にテストを実行し、ゲート用に結果を保存; `cases`: テストケース単位
python3 scripts/cr_check.py check CR-001 --root <プロジェクト> # CR で未対応の文書 / テスト / TASK
python3 scripts/spec_check.py fields|code|files --root <プロジェクト> # 表間の項目の一致 · 文書とコードの一致 · コードが TASK に属するか
python3 scripts/rules.py [file] --root <プロジェクト>      # パックの静的ルール、import 境界(--deadcode: デッドコード)
python3 scripts/formal_sync.py check --root <プロジェクト> # TLA+ モデルとコードのずれ
python3 scripts/decision.py list --root <プロジェクト>     # Claude が自ら下した決定のログ
python3 scripts/impact.py --run --root <プロジェクト>      # 未コミットの変更 → 呼び出し元 → 対応するテスト → 実行
python3 scripts/repro.py <レビュー報告書> --root <プロジェクト>  # critical / major の指摘の再現コマンドを一覧表示; --run <ID> を付けると実行
claude --plugin-dir .
# Claude Code 内で:
/sdlc-builder:init
```

## コマンド

| コマンド | フェーズ / 目的 |
|---|---|
| `/sdlc-builder:init` | プロジェクトの初期化 |
| `/sdlc-builder:plan` | 計画 + 要件 |
| `/sdlc-builder:design [basic\|detail\|ui …]` | 設計; `ui` = 画面、デザイントークン、Figma / Penpot(MCP)、コードとデザインの比較 |
| `/sdlc-builder:qa [レベル] [mutants]` | テストケースとテストスクリプトの設計(example / property / snapshot / fuzz 技法); `mutants` = 生き残ったミュータントに対するケースを追加 |
| `/sdlc-builder:implement [TASK-xxx\|next\|all\|breakdown]` | タスク単位のコード + 単体テスト |
| `/sdlc-builder:test [レベル]` | テスト実行、結果記入、バグ報告; config で有効にした場合は mutation / fuzz |
| `/sdlc-builder:review [フェーズ\|file\|ID]` | レビュー + ゲート + ベースライン承認 |
| `/sdlc-builder:release [バージョン]` | リリースノート、デプロイ、ロールバック、振り返り · `uat`: リリースノート付きの中間 UAT 版 · `close <バージョン>`: バージョンの確定、アーカイブ、新サイクル開始 / プロジェクト種別の変更 |
| `/sdlc-builder:status [flow]` | 進捗、警告、次のステップ; `flow` = 全フェーズの図 + 現在位置 |
| `/sdlc-builder:create-flow <command>` | プロジェクト向けにコマンドの手順を変更(削除 / 変更 / 追加)→ `.sdlc/flows/<command>.yaml` |
| `/sdlc-builder:add-command <名前>` | プロジェクト独自のコマンド(`/<名前>`)を追加。開発手法のフェーズとして組み込むことも可能 |
| `/sdlc-builder:memory [record\|search\|merge\|migrate\|sync\|lessons]` | SSOT メモリ |
| `/sdlc-builder:security [deps\|sast\|secret\|agentic\|dast [URL]]` | セキュリティ検査: 依存関係(osv-scanner)、ソース(semgrep)、シークレット(trivy)、稼働中のアプリ(nuclei)、エージェント型システム(OWASP ASI に基づくレビュー、AIVSS 採点)→ 報告書、BUG、ゲート |
| `/sdlc-builder:trace [check\|update\|rebuild\|<ID>]` | トレーサビリティマトリクス: 欠落、カバレッジ、ID のつながり |
| `/sdlc-builder:analyze [overview\|source-tree\|impact <変更>]` | 既存コードベースの現状、ソースツリー、影響分析 |
| `/sdlc-builder:adopt [source-tree\|map\|inventory\|reconcile\|security\|gap-plan\|docs\|tests\|baseline] [module]` | 既存システム向けに `init` の後で一度だけ実行: ソースツリー、スタック別マップ、旧文書とコードの突き合わせ、セキュリティスキャン、ギャップ対応計画、現状文書 `[as-is]`、振る舞いを維持するテスト、ベースライン |
| `/sdlc-builder:migrate-plan [inventory\|mapping\|strategy\|verify\|cutover]` | 移行計画(`docs/migration/`) |
| `/sdlc-builder:export <file.md\|ディレクトリ> [--slides html\|pptx] [--template ...]` | Markdown → スライド(HTML / `.pptx`)に出力し、週次報告、インクリメントレビュー、リリースノートなどの発表に使用; または → プロジェクトのテンプレート(`office.template_dir`)による `.xlsx`(なければ既定スタイル); ワイヤーフレーム / 図を Excel のセルで再描画、または Claude in Excel に引き継ぎ |
| `/sdlc-builder:pm [schedule\|issue\|risk\|qa\|defect\|report]` | PM: WBS + 見積り、課題、リスク、顧客 Q&A、不具合一覧、週次報告(進捗報告書) |

## テスト品質

設定は `.sdlc/config.yaml` → `test:`(ひな形: `skills/init/config.template.yaml`)。スタック別のライブラリ / コマンドはパックの **Kỹ thuật test**(テスト技法)の節にあります。

| キー | 既定値 | 効果 |
|---|---|---|
| `strategy` | `pyramid` | `trophy`: 実 DB を使う結合 / E2E テストを優先; IT に `covers: <file\|ディレクトリ/\|glob>` と書くと、ヘルスチェックフックがテスト済みとみなす |
| `techniques` | `[property, snapshot]` | qa-engineer がテスト仕様書の **Kỹ thuật**(技法)列で選択できる技法 |
| `mutation.enabled` | `false` | **ユーザーが自分で有効化** — `/sdlc-builder:test` の mutation ステップ(単体 / 結合、変更されたコード); `threshold > 0` → ゲート基準になる |
| `fuzz.enabled` | `false` | **ユーザーが自分で有効化** — 技法が `fuzz` のケースを実行(パーサー、インポート、公開 API)。クラッシュ → BUG + コーパス |

### 複雑なロジック向けの不変条件 + TLA+(詳細設計)

DD(詳細設計)に状態機械、重なり合う条件、リトライ、並行処理、多段階承認がある場合、designer がモデル化の必要なモジュールを提案します(`formal.tla.confirm: true`(既定)はユーザーが一覧を承認、`false` は designer が判断)。その後、**不変条件(INV-xxx)を先に**書き、続いてモデル `models/<module>.tla` + `.cfg`(+ `.reach.cfg`: 到達できなければならない状態)を書きます。`/sdlc-builder:design detail` の `model-check` ステップは `scripts/tla_check.py` を実行します:

- ランナーは `statechart`(pstack — 違反したルールごとの最短エラー経路、Mermaid 図; Node ≥ 22.18 + `mise` が必要)または `tlc`(`tla2tools.jar` + java)— `config.formal.tla.*`。
- 反例 → designer が DD / モデルを修正(不変条件は緩めない)し、Counterexample 表に `CE-n` を記録 → qa がコード上でエラー経路を再現する `model` テストと、INV ごとの property テストを作成。
- design-detail ゲート: `result.json` が `ok` で、`sha256` が現在のモデルと一致すること。
- 実行可能な例: [`examples/tla/booking/`](examples/tla/booking/README.md)。詳しいガイド: [USER-GUIDE.ja.md](USER-GUIDE.ja.md) の A5b 節。

E2E ハーネス: pstack をインストール済みの場合、`/pstack:create-verification-skill` でスキル `verify-<app>` を生成し、プロジェクトのパックの `skills:` に記載できます。

## セキュリティ

`scripts/security_scan.py` はインストール済みのツールを実行し、結果を共通の形式で `test-design/test-reports/security/` にまとめます。設定は `.sdlc/config.yaml` → `security:`。ツールは各自でインストールしてください。ツールがない種別は `missing` と報告され、問題なしとはみなされません。

| 種別 | ツール | 備考 |
|---|---|---|
| `deps` | osv-scanner v2 | パッケージ名 + バージョンを osv.dev に送信 |
| `sast` | semgrep | semgrep.dev からルールを取得。コードは送信しない |
| `secret` | trivy | `.gitignore` の対象ファイルはスキップ |
| `dast` | nuclei | localhost または `security.dast.allow_hosts` のホストのみ; 攻撃ペイロードは `active: true` のときのみ |

AI エージェントを含むシステム → `agentic`: reviewer が[共通チェックリスト](skills/security/agentic.md) + フレームワークのパックに従って悪用経路(プロンプトインジェクション → ツール、メモリ、MCP など)を探し、`scripts/aivss.py` で採点します。`maf` パック(Microsoft Agent Framework、Python)を同梱しています。他のフレームワークは、プロジェクトのパック / スキルを作成してください。

ゲート: critical / major の指摘が残っている場合、implement フェーズ以降をブロックします。**release** では、`security.required`(既定 `[deps, sast]`)が現在のコードそのものに対してスキャン済みである必要があります。0.1.4 からアップグレードするプロジェクトでまだ適用したくない場合は `required: []` を設定してください。
