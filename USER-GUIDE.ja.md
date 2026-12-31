# 利用ガイド — sdlc-builder

[English](USER-GUIDE.md) | [Tiếng Việt](USER-GUIDE.vi.md) | **日本語**

プラグイン利用者向けのトレーニング資料です。パート A は全員(PM、BA、Dev、QA)向けで、プロセスを理解するためのものです。パート B は日常的にコマンドを実行する人向けです。

> フェーズの順序と完了基準の**正**は `methodologies/<methodology>.yaml` で、その上に `project-types/<プロジェクト種別>.yaml` を適用します。本書は読みやすいように説明し直したものです。プロジェクト内では `/sdlc-builder:status flow` で**自分のプロジェクトに合った**プロセスを確認してください。
> YAML を変更したら → 本書も更新してください。

---

# パート A — プロセス

## A1. プラグインの役割

`sdlc-builder` は、プロジェクトを SDLC の各フェーズ(要件 → 設計 → テスト設計 → コード → テスト → リリース)に沿って進めます。各フェーズには、Claude が作業するための**コマンド**、テンプレートに基づく**成果物**、次のフェーズに進む前に通過すべき**ゲート**(条件)があります。

開発手法: **Waterfall**(A3)、**Hybrid waterfall**(A4)、**V-Model**(A4b)、**Agile**(A4c)。Waterfall と Hybrid が最も整備されています。V-Model と Agile は独自の完了基準をまだ宣言していません(各節の注意を参照)。

## A2. 全フェーズ共通のリズム — 最も重要なこと

すべてのフェーズが**同じリズム**で進みます:

```
① フェーズのコマンドを実行      →  Claude が文書、コード、テストを作成 / 更新
   ↳ 自動: ヘルスチェック(コード: build/lint/単体テスト · 文書: 構造、ID、Q&A)— 失敗時は Claude が自動修正、最大 3 回
② 質問に回答(あれば)          →  docs/questions/
③ コマンドの最後にレビュー(ゲート)が自動実行 → reviewer が完了基準を 1 つずつ採点 + 欠陥を探す
   (open の質問が残っている → 停止して待つ。回答後に /sdlc-builder:review <フェーズ> を実行)
④ レビュー不合格 → Claude が自動修正して再レビュー、最大 3 回。それでも不合格の場合のみ質問する
⑤ 承認者が確認                  →  フェーズ DONE、文書をロック(ベースライン、.sdlc/locks.json)、次のフェーズへ

各コマンドの最後に、Claude は**結果報告**を出力します: ステップ別・チェック種別(ヘルスチェック、完了基準、テストケース、レビュー)別の ✅ pass / ❌ fail / ⏭ スキップの件数、各 fail の説明(原因、自動修正した内容、誰が何をすべきか)、スキップの理由。

implement フェーズ: 各 TASK は  コード → 単体テスト(自動修正 ≤3)→ コードレビュー(自動修正 ≤3)→ done  の順に進む。
```

```mermaid
stateDiagram-v2
  [*] --> not_started
  not_started --> in_progress: コマンドを実行
  in_progress --> in_review: 成果物あり
  in_review --> in_progress: レビュー不合格 → 修正
  in_review --> approved: レビュー合格 + 承認者が確認
  approved --> in_progress: 変更要求が承認された
  approved --> [*]
```

**フェーズが DONE になる条件:** 成果物が揃っている · すべての完了基準を満たす(または理由付きで免除)· critical / major の欠陥が残っていない · フェーズの質問に `open` がない · 承認者がいる(既定 `gates.approval: human`)。

## A3. Waterfall

```mermaid
flowchart TD
  init([init]) --> plan[plan<br/>要件 + 計画]
  plan --> db[design basic<br/>基本設計 + 画面]
  db --> dd[design detail<br/>詳細設計]
  dd --> qa[qa<br/>テスト計画 + 全レベルのテストケース]
  qa --> impl[implement<br/>コード + 単体テスト]
  impl --> ut[test unit] --> it[test integration] --> st[test system] --> at[test acceptance]
  at --> rel[release]
  classDef r fill:#eef,stroke:#669
  class plan,db,dd,qa,impl,ut,it,st,at,rel r
```
*各ボックス: コマンドが最後にレビューを自動実行 → 承認。レビューを手動で再実行する場合: `/sdlc-builder:review <フェーズ>`。*

| # | フェーズ | コマンド | 担当(エージェント) | 主な成果物 | 承認者 |
|---|---|---|---|---|---|
| 0 | 初期化 | `/sdlc-builder:init` | — | ディレクトリ構成、`.sdlc/`、`CLAUDE.md`、`.claude/settings.json` | — |
| 1 | 要件 | `/sdlc-builder:plan` | requirements-analyst | `docs/01-requirements/srs.md`、`project-plan.md`、`docs/questions/` | BA / 顧客 |
| 2 | 基本設計 | `/sdlc-builder:design basic` | designer(+ UI 部分はメインセッション) | `docs/02-basic-design/`: basic-design, db-design, api-spec, message-list, permission-matrix, screens/ | アーキテクト / 顧客 |
| 3 | 詳細設計 | `/sdlc-builder:design detail` | designer | `docs/03-detail-design/<module>.md` | Dev リード |
| 4 | テスト設計 | `/sdlc-builder:qa` | qa-engineer | `test-design/test-plan/`、`test-cases/`(UT, IT, ST, UAT) | QA リード |
| 5 | プログラミング | `/sdlc-builder:implement` | implementer(タスクごとに 1 エージェント) | コード + 単体テスト、state 内の TASK | Dev リード(コードレビュー) |
| 6 | 単体テスト | `/sdlc-builder:test unit` | tester | テスト仕様書内の結果、報告書、BUG | QA リード |
| 7 | 結合テスト | `/sdlc-builder:test integration` | tester | 同上 | QA リード |
| 8 | システムテスト | `/sdlc-builder:test system` | tester | 同上 | QA リード |
| 9 | UAT | `/sdlc-builder:test acceptance` | tester + 顧客 | 同上 | 顧客 |
| 10 | リリース | `/sdlc-builder:release` | release-manager | `docs/05-release/<バージョン>/`: リリースノート、チェックリスト、ロールバック | PM / 運用 |

## A4. Hybrid waterfall

最初と最後は waterfall と同じ(プロジェクト全体で 1 回)で、中間は**インクリメント**(1 画面 / 小さな機能群)**ごとに順次**進めます。インクリメントは**重なって進みます**。ある画面の BD が終わればすぐにその画面の DD + コードに入り、他の画面の BD を待ちません。INC-01 がコーディング中に INC-02 は DD、INC-03 は BD を進めます。

```mermaid
flowchart TD
  init([init]) --> plan[plan]
  plan --> db[design basic<br/>基盤 BD]
  db --> qs[qa system<br/>ST + UAT テストケース]
  db --> ip[plan increments<br/>INC-01, INC-02... に分割]
  subgraph LOOP [各インクリメント — INC は並行して進む]
    ds[design screen<br/>画面 BD] --> dd[design detail] --> qu[qa unit<br/>UT + IT] --> impl[implement] --> tu[test unit<br/>UT + IT] --> ir[review increment<br/>デモ + 承認]
  end
  ip --> ds
  ir -- 全 INC 承認済み --> st[test system]
  qs --> st
  st --> at[test acceptance] --> rel[release]
```

| 段階 | フェーズ | コマンド | 備考 |
|---|---|---|---|
| 最初(1 回) | 要件 | `/sdlc-builder:plan` | |
| | 基盤の基本設計 | `/sdlc-builder:design basic` | アーキテクチャ、共通規約、機能 + 画面一覧、基盤 DB。インクリメントが独立して進められるよう安定していること。画面ごとの仕様はまだ書かない |
| | ST + UAT テストケース | `/sdlc-builder:qa system` | 各インクリメントの画面 BD が承認されるたびに書き足す |
| | インクリメント分割 | `/sdlc-builder:plan increments` | 画面ごとに順次進めたい場合 → 1 INC に 1 画面。基盤とリスクの高い部分を先に |
| 中間(各 INC、重なりあり) | 画面 BD | `/sdlc-builder:design screen INC-xx` | SCR、API の仕様。新しいメッセージ / 権限 / テーブルは共用台帳に**追加**のみ |
| | 詳細設計 | `/sdlc-builder:design detail INC-xx` | **そのインクリメント自身**の BD が承認済みであればよい |
| | UT + IT テストケース | `/sdlc-builder:qa unit INC-xx` | 実装済みの他インクリメントの回帰テストを含む |
| | プログラミング | `/sdlc-builder:implement` | |
| | UT + IT の実行 | `/sdlc-builder:test unit INC-xx` | |
| | インクリメントレビュー | `/sdlc-builder:review increment INC-xx` | 顧客にデモし、そのインクリメントを承認 |
| 最後(1 回) | システムテスト | `/sdlc-builder:test system` | **すべての**インクリメントが承認されて初めて開始可能 |
| | UAT | `/sdlc-builder:test acceptance` | |
| | リリース | `/sdlc-builder:release` | |

**時間軸上の重なり** — 3 インクリメント、各 1 画面の例:

```
               week 1   week 2   week 3   week 4   week 5   week 6
基盤 BD        ████
INC-01 SCR-001          BD ─ DD ─ UT case ─ code ─ test ─ review
INC-02 SCR-002               BD ─ DD ─── UT case ─ code ─ test ─ review
INC-03 SCR-003                     BD ── DD ─ UT case ─ code ─ test ─ review
qa system                    ───── 承認済み BD に応じて順次作成 ─────
```

- ゲートは**インクリメントごと**に判定します。INC-02 の DD には INC-02 の BD の承認だけが必要で、INC-01 がコーディング中でも INC-03 の BD はブロックされません。依存関係がある場合(increment-plan の *Phụ thuộc*(依存)列)→ 依存先インクリメントの同じフェーズを待ちます。
- **文書のロック**: 基盤 BD(`basic-design.md`)は承認後すぐにロックされます。インクリメントのフェーズを承認 → そのインクリメントのファイル(SCR、DD、テスト仕様書)だけをロックします。
- **共用台帳**(`message-list.md`、`permission-matrix.md`、`db-design.md`、`api-spec.md`)はインクリメントの進行中は開いたままで、新しい項目の**追加**だけができます。他のインクリメントが使用中の項目の変更 / 削除 → CR。全インクリメントの画面 BD が承認されると → `docs/02-basic-design/` 全体をロックします。
- 途中での機能 / 画面の追加 = 基盤 BD の変更 → CR とし、その後インクリメントに割り当てます(increment-plan を更新)。
- `INC-xx` を指定しない → 直近に作業したインクリメントを使用します。`SCR-xxx` / `REQ-xxx` を指定 → その ID を含むインクリメントを自動で探します。

## A4b. V-Model

waterfall と似ていますが、各設計レベルがテストレベルと**対**になります。ある設計レベルが承認されたら、1 つ下のレベルの設計と並行して、そのレベルのテストケースを**すぐに**書きます。全設計の完了を待って `qa` を行うのではありません。右側では下から上へテストを実行します。トレーサビリティは**必須**です(`traceability: required`)。

```mermaid
flowchart LR
  plan[plan<br/>要件] --> db[design basic] --> dd[design detail<br/>+ module design] --> impl[implement]
  impl --> tu[test unit] --> ti[test integration] --> ts[test system] --> ta[test acceptance] --> rel[release]
  plan -.-> qa_a[qa acceptance] -.-> ta
  db -.-> qa_s[qa system] -.-> ts
  dd -.-> qa_i[qa integration] -.-> ti
  dd -.-> qa_u[qa unit] --> impl
  qa_u -.-> tu
```
*破線: 設計 ↔ テストの対。`implement` には `design detail` **と** `qa unit` の両方の承認が必要です。*

| 左側(設計) | コマンド | 対になるテスト設計 | コマンド | テスト実行 | テストケースの出力先 |
|---|---|---|---|---|---|
| 要件 | `/sdlc-builder:plan` | Acceptance | `/sdlc-builder:qa acceptance` | `test acceptance` | `test-design/01-acceptance-test/` |
| 基本設計 | `/sdlc-builder:design basic` | System | `/sdlc-builder:qa system` | `test system` | `test-design/02-system-test/` |
| 詳細設計 + モジュール | `/sdlc-builder:design detail` | Integration | `/sdlc-builder:qa integration` | `test integration` | `test-design/03-integration-test/` |
| (モジュール、DD 内) | | Unit | `/sdlc-builder:qa unit` | `test unit` | `test-design/04-unit-test/` |

- 詳細設計は `docs/03-detail-design/` + `docs/04-module-design/`(モジュール / ユニットレベル)に書きます。リリース: `docs/05-release/<バージョン>/`。
- 全体テスト計画: `/sdlc-builder:qa plan` → `test-design/00-test-plan/`。テスト報告書は各テストレベルと同じディレクトリに置きます。
- `qa acceptance` は `plan` の承認後すぐに、`design basic` と並行して実行できます。同様に `qa system` は `design detail` と並行できます。
- トレーサビリティマトリクスは対がすべて揃っている必要があります: REQ ↔ acceptance、BD ↔ system、DD ↔ integration、module ↔ unit。不足があれば reviewer がゲートをブロックします。
- **注意**: `v-model.yaml` にはまだ `exit_criteria` がありません → ゲートは成果物、critical / major の欠陥、`open` の質問、承認者だけを見ます。基準を追加するには、`methodologies/v-model.yaml` に `exit_criteria` を追加するか、`project-types/<種別>.yaml` に `exit_criteria.<フェーズ>`(`add` / `replace`)を追加します(`skills/sdlc-core/gates.md` を参照)。

## A4c. Agile

**スプリント**単位で繰り返します。各スプリントでは、選択したストーリーを範囲として、全フェーズを軽量に実施します。スプリントの終わり(`release` 承認)→ `iteration + 1`、全フェーズが `not-started` に戻ります。前スプリントの文書はベースラインとしてそのまま残ります。

```mermaid
flowchart LR
  init([init]) --> plan
  subgraph SPRINT [各スプリント — iteration N]
    plan[plan<br/>バックログ + スプリント計画] --> design[design<br/>軽量な設計]
    plan --> qa[qa acceptance<br/>AC に基づくテスト]
    design --> impl[implement]
    qa --> impl
    impl --> test[test] --> rel[release<br/>レビュー + 振り返り]
  end
  rel -- iteration + 1 --> plan
```

| フェーズ | コマンド | 成果物 | 備考 |
|---|---|---|---|
| バックログ + スプリント計画 | `/sdlc-builder:plan` | `docs/backlog/`(エピック、ユーザーストーリー + Given/When/Then の受け入れ基準)、`docs/sprints/sprint-<N>/plan.md` | 最初のスプリント: バックログを作成。以降: ストーリーを追加し、スプリント対象を選択 |
| 設計 | `/sdlc-builder:design` | `docs/design/`(UI: `docs/design/screens/`) | ストーリーに必要な分だけ。API、データモデル、理解に本当に役立つ場合のみ図。basic / detail に分けない |
| テスト設計 | `/sdlc-builder:qa acceptance` | `test-design/acceptance/`、`test-design/regression/` | plan の承認後すぐに design と**並行**して実行 |
| プログラミング | `/sdlc-builder:implement` | コード + 単体テスト | TASK は設計 + ストーリーから分割 |
| テスト | `/sdlc-builder:test` | 結果、BUG | 単一の `test` フェーズ。レベルに分けない |
| リリース + スプリントレビュー | `/sdlc-builder:release` | `docs/sprints/sprint-<N>/`: リリースノート、チェックリスト、ロールバック、`retro.md` | 承認後 → スプリント N+1 へ |

- トレーサビリティは推奨です(必須ではありません)。BD/DD 列は `Design` に統合し、使わない場合は IT/ST を省きます。
- 不明なストーリー → 同様に `docs/questions/` で質問します。`open` の質問はスプリントのゲートをブロックします。
- **注意**: `agile.yaml` には(V-Model と同様に)まだ `exit_criteria` がなく、独自の Definition of Done もありません。チームの DoD を使うには、`methodologies/agile.yaml` に `exit_criteria` を追加します。

## A4d. プロジェクト種別による違い

プロジェクト種別は**フェーズの順序を変えず**、フェーズの内容とゲート基準だけを変えます。上書きは `project-types/<種別>.yaml` にあり、すべての開発手法に適用されます。greenfield に上書きはありません。

| 種別 | 省略 / 省略可能なフェーズ | 違い |
|---|---|---|
| `greenfield` | — | 最初からすべて実施 |
| `feature` | — | `plan`: impact-analysis(`docs/features/<名前>/`)。設計はシステムの共通文書を直接更新し、変更前 / 後を記録し、既存アーキテクチャに合わせる。テスト: 影響範囲内の既存機能の回帰テスト |
| `maintenance` | 省略: `plan increments`、`review increment`(hybrid)。省略可能(確認あり): 設計の各フェーズ、`test integration` | `plan` = バグの受付 + 再現(`docs/issues/BUG-xxx.md`)。`qa`: 再現テストは修正前に失敗すること。`implement`: 根本原因を記録 |
| `migration` | — | `plan`: 旧システムの棚卸し。設計: 旧 → 新のマッピング、移行戦略。テスト: 旧 / 新の比較、データ照合、データ移行リハーサル。リリース: cutover-plan |

稼働中のシステムで旧文書がずれている、または不足している場合 → `init` の後に `/sdlc-builder:adopt` を実行します。モジュールごとに深さ(`full` / `basic` / `map`、詳しく行うのはこれから変更する部分だけ)を選び、文書とコードが矛盾する箇所は Claude が勝手に選ばずあなたに質問します。不足 / 不一致は `gap-plan.md` にまとめ、優先度はあなたが決めます。コードから作成した項目には `[as-is]` が付き、変更されるまで TASK / テストは要求されません。手順の詳細: [ADOPT-GUIDE.ja.md](ADOPT-GUIDE.ja.md)。

顧客承認済みの文書がすでにあるプロジェクト → `init` のときにベースラインとして登録できます。以後の変更は CR を通します。

## A5. 横断的な作業(特定のフェーズに属さない)

| 作業 | 場所 | ルール |
|---|---|---|
| **顧客への質問** | `docs/questions/`(Q-xxx) | 文書には `(chờ Q-xxx)`(Q-xxx の回答待ち)とだけ書く。`open` の質問はフェーズの**ゲートをブロック**する。いつでも回答でき、回答後 Claude が関連文書を更新 |
| **承認済み文書の変更** | `docs/change-requests/CR-xxx.md` | ベースラインを直接編集しない。CR を作成 → 影響分析 → 承認 → 更新 → 再レビュー。関連するすべての部分を修正するか、修正不要とあなたが確認して初めて CR を閉じられる |
| **決定、教訓** | `.sdlc/memory/decisions.md`(DEC)、`patterns.md`(PAT) | DEC はプラグイン / プロセスの動かし方を変える決定、または極めて大きな決定のみ。それ以外の決定は SRS、設計(共通ルール → 基本設計の共通規約)、ADR に置く。Claude が記録を提案し、あなたが同意した場合のみ書く。検索: `/sdlc-builder:memory search <キーワード>` |
| **トレーサビリティ** | `test-design/traceability-matrix.md` | REQ ↔ BD/DD/SCR ↔ テストケース ↔ TASK ↔ 結果。Claude が自動更新 |
| **議事録** | `docs/meeting-notes/` | 決定 → DEC、質問 → Q |

## A5b. テスト品質と形式検証

段階的な層になっており、必要に応じて順に有効化します。設定は `.sdlc/config.yaml`。スタック別のライブラリ / コマンドはパック(python, django, fastapi, odoo, spring-boot, vue3-ts)の **Kỹ thuật test**(テスト技法)の節にあります。

**1. 結合 / E2E テストの優先** — `test.strategy`

| 値 | 意味 |
|---|---|
| `pyramid`(既定) | 単体テストを多く、結合 / E2E テストを少なく |
| `trophy` | 実 DB / 実サービス(Testcontainers、docker compose)を使う結合テストが中心。単体テストは純粋なロジック(計算、検証)のみ。すべての IT シナリオにスクリプトが必要 |

`trophy` では、controller / repository に各層をモックした単体テストは不要です。IT ファイルの先頭に `covers: <file | ディレクトリ/ | glob>` コメントを書くと、implement 時のフックがそれらのファイルをテスト済みとみなします(IT はフック内では実行されず、`/sdlc-builder:test` で実行されます)。

```python
# tests/integration/test_booking_flow.py
# covers: src/app/booking/, src/repo/booking_repo.py
```

**2. テスト技法** — UT(グループ A)と IT のテスト仕様書の **Kỹ thuật**(技法)列

| 技法 | 使う場面 | 有効化 |
|---|---|---|
| `example` | 既定 — 具体的な入力と具体的な結果 | 常時 |
| `property` | 不変条件型のルール: 合計 ≥ 0、serialize ↔ parse、2 回実行 = 1 回実行、旧 vs 新(migration) | `test.techniques`(既定で有効) |
| `snapshot` | 構造化され安定した出力: JSON レスポンス、コンポーネントの描画、出力ファイル | `test.techniques`(既定で有効) |
| `model` | DD の TLA+ エラー経路(反例)を実際のコードで再現 | DD にモデルがあれば自動 |
| `fuzz` | 信頼できない入力: パーサー、ファイルインポート、公開 API | `test.fuzz.enabled: true` |

reviewer が検出するもの: 振る舞いが壊れても失敗しないテスト(緩い assert、モックが呼ばれたことだけの assert)、設計が変わっていないのに行われたスナップショット更新、合格させるために緩めた property テスト。

**3. テストスイートの品質測定** — 既定は**無効**。自分で有効化します

| 機能 | 有効化 | 実行場所 | 結果 |
|---|---|---|---|
| ミューテーションテスト | `test.mutation.enabled: true` | `/sdlc-builder:test unit` / `integration`、全テスト合格後。変更されたコードのみ(`scope: changed`) | ミューテーションスコア + 生き残ったミュータントの一覧を `test-design/test-reports/mutation-*.md` に出力。生き残ったミュータントは **BUG ではない** → `/sdlc-builder:qa <レベル> mutants` でケースを追加。`threshold > 0` → しきい値未満ならゲートをブロック(最初は `0` のまま報告のみ) |
| ファジング | `test.fuzz.enabled: true` | `/sdlc-builder:test`、技法が `fuzz` のケース、ターゲットごとに最大 `fuzz.time_budget` | クラッシュ → NG + BUG。クラッシュした入力は回帰用としてコーパスに保存 |

**4. 複雑なロジック向けの不変条件 + TLA+**(詳細設計)— `formal.tla.enabled`(既定で有効。DD が複雑な場合のみ適用)

処理に状態機械、多くの重なり合う条件、リトライ / タイムアウト、並行操作、多段階の承認ワークフローがある場合:

0. **モデルが必要な DD を選ぶ** — DD を書く前に、designer がモジュールごとにモデルの要 / 不要 + 理由を提案します。`formal.tla.confirm: true`(既定)→ **あなたが一覧を承認**(モジュールの除外 / 追加)し、その決定が最終で、reviewer は蒸し返しません。`false` → designer が判断し、reviewer は引き続き確認します(複雑なモジュールを除外 → major)。モデルを作らないモジュール → DD に「Không áp dụng — <理由>」(適用外)と書き、TLC は不要です。
1. designer が**不変条件 INV-xxx の表を先に**書きます(要件 / 業務ルールに基づく平易な文)— DD の第 8 節。
2. 次にモデル `models/<module>.tla` + `.cfg`(小さな検査範囲: 各集合 2〜3 要素)+ `.reach.cfg`(到達できなければならない状態)+ 任意で `.view.ts`(平易な文による図)を書きます。
3. `model-check` ステップが TLC を実行します(`scripts/tla_check.py`)。違反あり → **最短のエラー経路**を 1 ステップずつ表示 → designer が設計を修正し(不変条件を緩めてはならない)、Counterexample 表に `CE-n` を記録します。
4. design-detail ゲート: モデルが合格し、結果が現在のモデルファイルと一致すること。
5. qa-engineer: 各 `CE-n` → コード上でエラー経路を再現する `model` テスト。各 INV → stateful な property テスト。`/sdlc-builder:trace check` がテストのない INV / CE を報告します。

ランナー(`formal.tla.runner: auto`): インストール済みなら pstack の **statechart**(Node ≥ 22.18 + `mise` が必要。初回に TLC + Java を自動インストール)で、Mermaid の状態遷移図付き。なければ **tlc**(`tla2tools.jar` + java、`formal.tla.tla2tools` を設定)。完全な例: [`examples/tla/booking/`](examples/tla/booking/README.md)。

## A5c. 決定的チェック — まず機械、次にエージェント

スクリプト / ツールで判定できることは**機械が判定**します(再実行しても同じ結果で、トークンを消費しない)。エージェント(reviewer、プロンプト)には判断が必要な部分だけが残ります。

| 作業 | ツール | 実行タイミング |
|---|---|---|
| ゲート条件(成果物、質問、トレーサビリティ、TLA+、テストスクリプト、テスト合格、mutation) | `scripts/gate_check.py [フェーズ]` | `/sdlc-builder:review` で reviewer の前; `status` |
| トレーサビリティ(欠落、孤立、未解決 ID、テストのない INV / CE、マトリクス) | `scripts/trace_check.py check \| chain <ID> \| rebuild` | `trace`、ゲート |
| スタック別の静的ルール(既存の ruff / eslint ルール + パックの正規表現) | `scripts/rules.py [file]` — パックの **Rule tĩnh**(静的ルール)の節 | implementer 終了時のフック(`health_check.code` に `rules` がある場合)、`review code` |
| import 境界(どの層がどの層を import できるか) | import-linter / dependency-cruiser / ArchUnit — `/sdlc-builder:implement conventions` で作成 | 静的ルールと同じ(設定ファイルがある場合)。ArchUnit はテストと一緒に実行 |
| デッドコード / 未使用の export | vulture / knip(`rules.py --deadcode`) | `review code`。変更ファイルに関係する部分だけを報告 |
| TLA+ モデル | `scripts/tla_check.py` | `design detail` |
| セキュリティ: 依存関係、ソース、シークレット、稼働中のアプリ | `scripts/security_scan.py [deps\|sast\|secret\|dast]` | `security`、`review code`、`test system`(dast、ターゲットがある場合)、`release` |
| テストケースごとの実際のテスト結果(JUnit XML) | `scripts/junit_report.py run [<スイート>] \| cases` | `review code`、`test`、ゲート、トレーサビリティマトリクス |
| CR で未対応の部分(文書、テスト、TASK、コード内の旧名称) | `scripts/cr_check.py impact \| open \| check \| ack` | CR の作成 / クローズ、ゲート |
| 項目が DB / API / 画面 / DD / チェック仕様の間で一致; API とテーブルがコードと一致; コードが TASK に属する | `scripts/spec_check.py fields \| code \| files` | `design`、`implement`、`review`、ゲート |
| 変更の影響範囲(変更されたシンボル → 呼び出し元 → 対応するテスト → 実行; 影響を受けるがテストのないファイル) | `scripts/impact.py [--base ref \| --files …] [--run]` | `review code`(テストを実行)、`analyze impact`(実行しない) |
| 画面 → API → 処理関数 → テーブルのマップ(FastAPI、Vue 3 は標準対応; 他のスタック: プロジェクトの `stack.commands.system_map`)、フロントエンドとバックエンドの不一致 | `scripts/system_map.py [ソースディレクトリ]` | `analyze overview` |
| レビュー指摘が本物か(欠陥がある間は再現コマンドが失敗し、修正後は合格する) | `scripts/repro.py <レビュー報告書>` でコマンドを一覧表示 → `--run <ID> [--expect pass]` で実行(ダイアログにコマンドが表示され、あなたが承認) | `review code`、各修正ラウンドの後 |

**コードレビュー — 指摘は再現可能であること、影響は実際に実行して確かめること。** `review code` は diff に対して `impact.py` を実行します。変更されたシンボルを呼び出すすべての箇所のテストを実際に実行し、影響を受けるがテストのないファイルは reviewer が精読します。`critical` / `major` の各指摘には **repro**(欠陥がある間は失敗するコマンド、または reviewer が報告書に書くテスト)が必要です。`repro.py` がそれを実行し、失敗しない場合 → 指摘は質問に格下げされ、ゲートをブロックしません。修正後、repro は回帰テストになり、合格しなければなりません。無効化: `review.require_repro: false`。「diff を壊す」reviewer を追加(トークン消費が増える): `review.adversarial.enabled: true`、`models: [opus, sonnet]`。

**プロジェクトへのルール追加** — `.sdlc/packs/<pack>.md`(節の見出しはスクリプトが読み取るため、以下のとおりに書いてください):
```markdown
# python
extends: plugin:python

## Rule tĩnh (+)

| ID | File | Regex | Mức | Thông báo |
|---|---|---|---|---|
| PRJ-NO-PRINT | *.py | `print\(` | major | logger を使うこと |
```
重大度(`Mức`)が `critical` / `major` ならヘルスチェックをブロックし、`minor` は報告のみです。正当な理由のある違反 → その行に `sdlc-allow: <ID> <理由>` コメントを付けます(reviewer が理由を確認)。繰り返される教訓(`memory lessons`、同種のテスト失敗)→ Claude はまずルール化を提案し、ルールにできない場合だけ `patterns.md` に記録します。

## A6. 役割

| 役割 | 主に実行するもの | 承認対象 |
|---|---|---|
| PM | `init`, `status`, `status flow`, `pm`, `release` | project-plan、`docs/pm/`(WBS、課題、リスク、顧客 Q&A、不具合一覧、週次報告)、リリース |
| BA | `plan`、質問への回答 / 転送、`review plan` | srs |
| アーキテクト / Dev リード | `design basic`, `design screen`(hybrid), `design detail`, `review design`, `review code` | 設計、コード |
| Dev | `implement`, `test unit` | — |
| QA | `qa`, `test integration/system/acceptance`, `review qa`, `review test` | テスト仕様書、テスト報告書 |
| 顧客 | (PM/BA 経由)Q&A への回答、要件 / 基本設計の承認、UAT | srs、基本設計、UAT |

---

# パート B — コマンドの使い方

## B1. はじめに

1. プラグインをインストールします([README.ja.md](README.ja.md) を参照)。他のプロジェクトのコンテキストを消費しないよう、**プロジェクトスコープ**での有効化を推奨します。
2. プロジェクトのリポジトリで Claude Code を開き、`/sdlc-builder:init` を実行します。Claude が次のことを質問します:
   - 開発手法(waterfall / hybrid / ...)、プロジェクト種別(greenfield / feature / maintenance / migration)。
   - スタック(リポジトリにコードあり → 自動検出; まだない → 予定のスタックを質問)、デザインツール(Figma / Penpot?)。
   - 自動コミットの有無、ゲートの承認者、テスト戦略(`pyramid` / `trophy` — A5b を参照)。ミューテーションとファジングは質問されません。既定で無効なので、`.sdlc/config.yaml` で自分で有効化します。
3. 作成されたファイルを確認します: `.sdlc/profile.yaml`(プロジェクトの内容)、`.sdlc/config.yaml`(プラグインの動作)、`.sdlc/state.yaml`(現在位置)。チーム全体で共有するため `.claude/settings.json` と `.gitattributes` をコミットします。共有状態(`state.yaml`、`history.log`、`locks.json`、`memory/`)はコミットします。`.sdlc/state/` は個人用(作業中のインクリメント、コマンド実行ログ)なのでコミットしません。
4. プロセスを確認します: `/sdlc-builder:status flow`。

## B1b. Claude への依頼の書き方 — 5 つの要素

良い依頼(コマンドの引数、Claude の質問への回答、タスクの説明、BUG の説明)は最大 5 つの要素からなり、それぞれ 1 文です:

| 要素 | 例 |
|---|---|
| **目的** — 何がおかしいか、または何が欲しいか | 「昨日のデプロイ以降、CSV エクスポートで最終行が欠ける」 |
| **完了条件** — 合否が判定できること | 「6 万行のファイルで 6 万行すべてが出力される」。「もっと良く動く」「1 時間で終える」は不可 |
| **見たい証拠** | 「前 / 後の行数」、「テスト出力」、「前 / 後の p95」 |
| **分かっていること** | ジョブ ID、ログ、再現手順、リンク、BUG-xxx |
| **本当の制約** | 「先に再現してから修正」、「スキーマを変えない」、「コードはまだ変更せず分析のみ」 |

次の 2 つは書きません。**やり方**(Claude に探させる。より良い方法が見つかることもある)と、最初の段階での**原因についてのあなたの仮説**(調査があなたの指した場所に引っ張られる)です。仮説は Claude が問題を言い直した後に伝えるか、「仮説」と明記してください。

例:
```
/sdlc-builder:implement TASK-TUANHA-012
  (bugfix タスク)目的: リトライ後にユーザーへ通知が 2 件届く · 完了条件: 3 回リトライ → 通知はちょうど 1 件、
  再現テストが旧コードで失敗し、修正後に合格 · 既知: BUG-TUANHA-004、ジョブ 4812 のログ · 制約: notifications テーブルを変えない
```

タスク分割時(`implement breakdown`)、Claude は各タスクに 5 つの要素すべて(`goal`, `done_check`, `evidence`, `known`, `constraints`)とタスク種別を記録します:

| 種別 | 進め方 | タスクが `done` になる前に機械が確認する証拠 |
|---|---|---|
| `feature` | 共通の流れ | 完了条件を証明するコマンド / テスト、合格結果 |
| `bugfix` | 再現テストが**旧コードで失敗** → 根本原因(file:行)→ 根本で修正 | repro、修正前の失敗、修正後の合格、根本原因 |
| `perf` | ベースラインを 3 回以上測定 → 1 回に 1 つの変更 → 再測定; ノイズを超えて改善した場合に採用 | ベースライン、変更後、目標(数値)、測定回数; 変更後が改善し目標を達成していること |

Claude があなたに質問せずに自分で選んだこと(案、タスクの順序、advisor の意見の採用など)は決定ログに記録されます。`/sdlc-builder:status decisions` で確認できます。

## B2. コマンド一覧

| コマンド | 内容 | よく使う引数 |
|---|---|---|
| `/sdlc-builder:init` | プロジェクトの初期化 | `waterfall` · `hybrid` · `v-model` · `agile` |
| `/sdlc-builder:plan` | 要件、計画、質問 | `<要件ファイル>` · `increments`(hybrid) |
| (hybrid) | インクリメント単位のフェーズは `INC-xx` または `SCR-xxx` / `REQ-xxx` も受け取る | 例 `design screen INC-03` · `design detail SCR-002` · `qa unit INC-01` · `review increment INC-01` |
| `/sdlc-builder:design` | 設計; `detail` は DD が複雑な場合に TLA+ モデル検査のステップを含む; `model-sync` はコードがモデルから変わった場合に使用 | `basic` · `screen`(hybrid) · `detail` · `model-sync` · `ui spec` · `ui import <SCR-xxx \| url>`(Figma, Penpot) · `ui mockup SCR-xxx`(Penpot にワイヤーフレームを描画) · `ui tokens` · `ui check SCR-xxx` |
| `/sdlc-builder:qa` | テスト設計(example / property / snapshot / model / fuzz 技法) | `system` · `unit` · `integration` · `acceptance` · `<レベル> mutants`(生き残ったミュータントに対するケースを追加) |
| `/sdlc-builder:implement` | タスク単位のコーディング; コード規約の定義、ソースツリーの記述(該当する引数で呼んだときのみ実行) | `breakdown` · `next` · `all` · `TASK-xxx` · `conventions [update]` · `source-tree [update] [<ディレクトリ>]` |
| `/sdlc-builder:test` | テスト実行、結果記入; config で有効な場合は mutation / fuzz | `unit` · `integration` · `system` · `acceptance` |
| `/sdlc-builder:review` | レビュー + ゲート | `plan` · `design`(hybrid: `design screen INC-xx` / `design detail INC-xx`) · `qa` · `code` · `test` · `increment` · `release` · `<file>` · `<ID>` |
| `/sdlc-builder:release` | リリースノート、デプロイ、ロールバック; 中間 UAT 版(リリースノート); バージョン確定 → アーカイブ + 新サイクル(プロジェクト種別の変更可) | `<バージョン>` · `uat [バージョン]` · `close <バージョン>` |
| `/sdlc-builder:status` | 進捗、警告、次のステップ | `ngắn`(簡潔) · `đầy đủ`(詳細) · `flow` · `flow <フェーズ>` · `flow <command>`(コマンド内のステップ) |
| `/sdlc-builder:memory` | 決定、教訓 | `search <キーワード>` · `record` · `lessons` · `migrate` |
| `/sdlc-builder:security` | セキュリティ検査: スキャン、分類、BUG 作成 | (省略 = `deps` + `sast` + `secret`。プロジェクトにエージェントがあれば `agentic` も) · `deps` · `sast` · `secret` · `agentic` · `dast <URL>` |
| `/sdlc-builder:trace` | トレーサビリティマトリクス | `check` · `update` · `rebuild` · `<ID>` |
| `/sdlc-builder:adopt` | 稼働中のシステムをプロセスに取り込む(`init` の後に一度だけ; モジュール単位で実施し、再実行で続行) | `source-tree` · `map` · `inventory` · `reconcile` · `security` · `gap-plan` · `docs` · `tests` · `baseline` · `<module>` |
| `/sdlc-builder:analyze` | 既存コードベースの分析 | `overview [<module>]` · `source-tree [update] [<ディレクトリ>]` · `impact <REQ/BUG/CR>` |
| `/sdlc-builder:migrate-plan` | 移行計画 | `inventory` · `mapping` · `strategy` · `verify` · `cutover` |
| `/sdlc-builder:export` | Markdown → `.xlsx` またはスライド(HTML / `.pptx`)に出力 | `<file.md \| ディレクトリ>` · `--slides [html\|pptx]` · `--template` · `--out` |
| `/sdlc-builder:pm` | プロジェクト管理(PM) | `schedule` · `issue` · `risk [review]` · `qa [pick\|send\|answer]` · `defect` · `report` |

次のステップを忘れたら → `/sdlc-builder:status` が常に**次のステップ**を表示します。

## B3. セッション例 — waterfall、要件フェーズ

```
> /sdlc-builder:plan docs/input/customer-requirements.pdf
  Claude: srs.md(REQ 12 件)、project-plan.md、docs/questions/ に質問 5 件 Q-001..Q-005 を作成
          → 質問: すぐ回答できるものはどれか、顧客に送るものはどれか
> Q-001: はい、部門長が承認します。Q-002、Q-003 は顧客に送付、期限 10/25。
  Claude: REQ-003 を更新(業務上の決定は SRS に置き、DEC には書かない)
  ...(顧客が Q-002、Q-003 に回答)...
  Claude: open の質問が 2 件残っている → 未レビュー、plan フェーズは in-review で停止
> 顧客の回答 Q-002: 同時接続は最大 200 ユーザー; Q-003: 不要。
> /sdlc-builder:review plan
  Claude: 基準 6 件 — 5 件達成、1 件未達(バックアップ要件の不足); major の欠陥 1 件
          → 自動修正(requirements-analyst がバックアップの REQ を追加)→ 再レビュー: 合格
  Claude: 承認者は? > A さん(BA)、10/26 にメールで承認
  Claude: plan 承認済み、srs.md をロック。次のステップ: /sdlc-builder:design basic
```

## B3b. セッション例 — hybrid、画面ごとに順次実施

```
> /sdlc-builder:design basic
  Claude: 基盤 BD — アーキテクチャ、共通規約、BD-001..BD-006、SCR-001..SCR-004(一覧 + 遷移図)、基盤 DB
  ...レビュー → 承認 → basic-design.md をロック
> /sdlc-builder:plan increments
  Claude: 提案 INC-01(SCR-001 ログイン)、INC-02(SCR-002 ユーザー一覧、INC-01 に依存)、INC-03(SCR-003)、INC-04(SCR-004)→ あなたが確認
> /sdlc-builder:design screen INC-01
  Claude: SCR-001 + ログイン API; message-list に E0010..E0012 を追加 → レビュー → 承認(SCR-001 をロック)
> /sdlc-builder:design detail INC-01      ← SCR-002..004 の BD を待たない
> /sdlc-builder:design screen INC-02      ← INC-01 が DD の間に実行
  ...
> /sdlc-builder:status
  Claude: INC-01 implement ▶ · INC-02 design-detail 🔍 · INC-03 design-screen ▶ · INC-04 ○
          次のステップ: implement next(INC-01)· review design detail INC-02 · design screen INC-03
```

## B3c. セッション例 — V-Model、設計とテスト設計を並行

```
> /sdlc-builder:plan docs/input/requirements.pdf ...レビュー → plan を承認
> /sdlc-builder:qa acceptance                     ← design basic と並行して実行
> /sdlc-builder:design basic
  ...両方を承認
> /sdlc-builder:qa system                         ← design detail と並行
> /sdlc-builder:design detail
> /sdlc-builder:qa integration
> /sdlc-builder:qa unit                           ← implement はこのフェーズ + design detail を待つ
> /sdlc-builder:implement all
> /sdlc-builder:test unit → test integration → test system → test acceptance
> /sdlc-builder:trace check
  Claude: DD-004 ↔ IT の対が不足 → test-integration ゲートは未通過
```

## B3d. セッション例 — Agile、1 スプリント

```
> /sdlc-builder:plan docs/input/ideas.md
  Claude: バックログ: エピック 3 件、ストーリー 14 件(US-001..US-014、AC は Given/When/Then 形式);
          sprint-01/plan.md: 目標 + ストーリー 5 件 → あなたが確認
> /sdlc-builder:design                 ← スプリントの 5 ストーリーのみ
> /sdlc-builder:qa acceptance          ← design と並行
> /sdlc-builder:implement all
> /sdlc-builder:test
> /sdlc-builder:release 0.1.0
  Claude: docs/sprints/sprint-01/: リリースノート、チェックリスト、ロールバック; 振り返りの質問 3 件 → retro.md
> /sdlc-builder:review release         → 承認 → iteration = 2、全フェーズが not-started に戻る
> /sdlc-builder:plan                   ← スプリント 2: バックログから次のストーリーを選択
```

## B3e. セッション例 — TLA+ モデル付きの複雑な DD、続いてテスト

```
> /sdlc-builder:design detail DD-005
  Claude: TLA+ モデルの提案:
            ✅ DD-005 部屋予約の承認 — 2 人が同時に申請、承認 / 却下 / 取消が入り混じる
            ⏭ DD-004、DD-006 — CRUD / 検索
          同意しますか?
> 同意
  Claude: DD-005 → 第 8 節: INV-001「1 つの部屋に、同じ時間枠の
          approved な予約が 2 件存在しない」; モデル models/booking.tla(2 人、1 部屋、1 枠)
  Claude: model-check(statechart)— ❌ NoDoubleBooking 違反、4 ステップ:
          申請 (A) → 申請 (B) → A を承認 → B を承認
          → designer: 重複チェックが申請時のみ; 承認時にトランザクション内で再チェックするよう DD-005 を修正、CE-1 を記録
  Claude: 再度 model-check — ✅ 全ルール成立、到達必須の 3 状態すべてに到達
  ...review design → 承認
> /sdlc-builder:qa integration
  Claude: IT-007(model、Refer DD-005 INV-001 CE-1)が実 API で 4 ステップを再現;
          UT-031(property、stateful)— ランダムな操作列、各ステップ後に INV-001 を確認
> /sdlc-builder:implement next
> /sdlc-builder:test integration
  Claude: 24 OK · 0 NG — mutation(有効): スコア 78 %、生き残ったミュータント 6 件 → /sdlc-builder:qa integration mutants
```

## B4. よくある質問

プラグインのスクリプトが出力するメッセージはベトナム語です。以下では原文のまま引用し、訳を添えています。

| 状況 | 対処 |
|---|---|
| プロジェクトに当てはまらない基準でレビューが不合格になり続ける | Claude に「基準 X を免除する。理由は ...」と明確に伝える → 承認者とともにレビュー報告書に記録 |
| 承認済み文書を変更したい | 変更内容を Claude に伝える → Claude が CR を作成し、直接編集はしない |
| `open` の質問でゲートがブロックされる | 回答するか、責任者 + 期限を付けて `deferred` にする |
| フェーズを飛ばしたい(小さな修正) | プロジェクト種別の `skippable` にあるフェーズのみ(例: maintenance の design); または明確に依頼 → `gate_override` を記録 |
| 現在位置が分からない | `/sdlc-builder:status` または `status flow` |
| 回答しなかったときに Claude が自分で決めたことを見たい | `/sdlc-builder:status decisions` |
| ゲートが `formal-drift` を報告(TLA+ モデルの対象コードが変わった) | `/sdlc-builder:design model-sync`: 振る舞いの変更なし → 確認; 意図的な変更 → CR + モデル修正; コードがモデルに反する → BUG。release フェーズではずれがあるとブロック |
| レビュー指摘が「repro が失敗しない」という質問に格下げされた | repro で欠陥を証明できなかった。自分で確認し、本当に欠陥なら再現方法を Claude に伝える → 再レビュー |
| 証拠不足でタスクが差し戻された(`task-evidence`) | `bugfix` タスクには修正前に失敗 / 修正後に合格する再現テスト + 根本原因が必要; `perf` にはベースライン / 変更後 / 目標の測定値が必要。Claude が自分で埋めることは許されない |
| implement が行き詰まった | 単体テストが 3 回失敗 → Claude が advisor に相談 → 再割り当て; それでも行き詰まる → あなたに質問(ログは `.sdlc/state/health-last.json`) |
| Claude が「文書は承認済みで CR が必要」と言う | ベースラインロックのフックがブロックしている。正しいプロセスなので、変更内容を伝えて Claude に CR を作成させる |
| Hybrid: 他の画面の BD が未完了でも、ある画面の DD / コードを進めたい | 可能。ゲートはインクリメントごとに判定される。1 インクリメント 1 画面を推奨(`plan increments`) |
| Hybrid: 新しい画面の BD で、他の画面が使用中のメッセージ / 列を変更する必要がある | 直接編集しない → CR(新しい項目の追加なら CR は不要) |
| フックを無効にしたい | `.sdlc/config.yaml` → `hooks` の節 |
| Claude のコードがフレームワークの流儀に合わない(migration の漏れ、Odoo の access rule の漏れなど) | `.sdlc/profile.yaml` の `stack.packs` に正しいパック(python, django, fastapi, odoo, spring-boot, vue3-ts)があるか確認。プロジェクト独自のルール → `/sdlc-builder:implement conventions`(パックより優先) |
| プラグインのパックと異なるコマンド / チェックリストが必要、またはフレームワークのパックがない | `.sdlc/packs/<名前>.md` を作成 — プラグインのパックより優先; `extends: plugin:<名前>` で一部の節だけ上書き、`## <節> (+)` で追記。`skills/sdlc-core/packs/README.md` を参照 |
| インストール済みのコーディングスキル(Vue、Django など)を Claude に使わせたい | プロジェクトパックの先頭に `skills: <スキル名>` を書く; implementer / reviewer / qa が作業前にスキルを呼び出す(`config.packs.use_skills`) |
| 開発者 / Claude にファイルを正しい場所へ置かせたい | `/sdlc-builder:implement source-tree` → `docs/dev/source-tree.md`; implementer は新規ファイル作成時にこれを読む |
| 結合テストがある controller / repository に対し、implement フックが単体テストなしと報告する | IT ファイルの先頭に `covers: <file \| ディレクトリ/ \| glob>` を書く。プロジェクト全体を IT 優先に切り替える → `test.strategy: trophy` |
| テストスイートが欠陥を検出できるか知りたい | `test.mutation.enabled` を有効化(パックに記載のツールが必要: mutmut / Stryker / PIT)。生き残ったミュータント → `/sdlc-builder:qa <レベル> mutants` |
| パーサー / 公開 API をファジングしたい | `test.fuzz.enabled` を有効化; qa が該当ケースに `fuzz` 技法を付ける |
| `design detail` のたびに TLA+ が必要な DD を聞かれたくない | `formal.tla.confirm: false` — designer が判断(理由は DD に記録し、reviewer も引き続き確認) |
| モデルなしで DD を承認したが、後で必要になった | DD はロック済み → CR の後、そのモジュールの `design detail` を再実行 |
| model-check ステップが `không tìm thấy runner TLA+`(TLA+ ランナーが見つからない)と報告 | pstack + `mise`(statechart)をインストールするか、`tla2tools.jar` をダウンロードして `formal.tla.tla2tools` を設定。モデル化しない場合 → `formal.tla.enabled: false` |
| TLC がルール違反を報告するが、そのルールが業務に合わなくなっている | モデルのルールを緩めない。顧客に確認(質問 Q)し、CR で要件 / DD を変更してから INV を変更 |
| model-check の結果に `unreachable` がある | モデルがその状態に到達しない → ルールの合格に意味がない; モデルを修正(多くは action の条件が厳しすぎる) |
| 状態遷移図が読みにくい(ラベルが TLA+ の値) | `models/<module>.view.ts`(`state`, `step`, `title`)を追加 — `examples/tla/booking/booking.view.ts` を参照 |
| 現在のフェーズがゲート条件を満たすか知りたい(トークン消費なし) | `python3 <plugin>/scripts/gate_check.py [フェーズ] [--increment INC-xx]` — ❌ 機械が検出、⚠️ 警告、👤 reviewer が評価する基準。`/sdlc-builder:review` は reviewer の前にこれを自動実行 |
| implement フックがルール違反(`rules`)を報告するが、コードは意図的 | その行に `sdlc-allow: <ID> <理由>` を追加; ルールがプロジェクトに合わない → プロジェクトパックの Rule tĩnh の節を上書き(`(+)` なし = 全面置換) |
| ルール用ツールが未インストール(ruff, eslint, vulture, knip) | `rules.py` は `[bỏ qua] … công cụ chưa cài`(スキップ、ツール未インストール)と報告し、ブロックしない; ルールを有効にするには dev dependency に追加 |
| ゲートが `security` ❌ を報告 | `test-design/test-reports/security/<種別>.md` を確認: 修正するか理由付きで除外し(`/sdlc-builder:security` 第 3 節)、再スキャン。`code đã đổi sau lần quét`(スキャン後にコードが変わった)→ 再スキャンのみでよい |
| ゲートが `test-report` ❌ / ⚠️ を報告 | 報告書がない、またはコードが変わった → `python3 <plugin>/scripts/junit_report.py run`。`chưa khai stack.commands.test_report`(未宣言)→ `skills/sdlc-core/stacks.md` に従ってコマンドを追加。`không có trong báo cáo`(報告書にない)→ Refer 列(`file::名前`)を直すか、テスト名に ID を入れる |
| `Chưa gọi implementer: pha cần trước chưa duyệt`(implementer を呼び出していない: 前提フェーズが未承認) | 示されたフェーズを承認(`/sdlc-builder:review <フェーズ>`)。回避する場合 → 理由付きの `gate_override` の記録を依頼し、ダイアログで同意。無効化: `hooks.phase_guard: false` |
| implementer が `… (test có sẵn)`(既存のテスト)を変更しようとしているというダイアログ | 要件 / テスト仕様が本当に変わった場合のみ同意。コードが原因でテストが失敗している → 拒否し、エージェントにコードを直させる |
| セッション開始時に `Tài liệu đã duyệt bị đổi qua Bash`(承認済み文書が Bash 経由で変更された)/ `Hook lỗi`(フックエラー)と表示 | 示された文書の `git diff` を確認し、元に戻すか CR を作成。フックエラー = チェックがスキップされた。詳細は `.sdlc/state/runs.log` |
| ゲートが `tiêu chí chấp nhận chưa có test nào ghi ID này`(この受け入れ基準の ID を参照するテストがない)と報告 | リンク / Refer 列に `REQ-xxx.n` を書いたテストケースを追加(`/sdlc-builder:qa`)。どの基準にテストがあるか: `trace_check.py chain REQ-xxx` |
| ゲートが `fields` / `code-spec` / `task-files` を報告 | `python3 <plugin>/scripts/spec_check.py fields`(または `code`, `files`)で全件を確認。誤っている側を修正; 意図的な差異 → 表のその行に `[差異: 理由]` を書く(承認済み文書 → CR を通す) |
| CR を閉じられない / ゲートが `change-request` を報告 | `python3 <plugin>/scripts/cr_check.py check CR-xxx` で残りを一覧表示: 修正するか、理由付きで修正不要と確認。`chưa có mốc`(基準点がない)→ 以前に作成された CR: `cr_check.py open CR-xxx <項目> --base <変更前のコミット>` |
| Microsoft Agent Framework 以外のエージェントフレームワークを使っている | `## Checklist agentic` の節を持つ `.sdlc/packs/<名前>.md` を作成し、`stack.packs` に追加; 独自のプロセスが必要 → プロジェクトのスキルまたは `/sdlc-builder:create-flow security`。ひな形: `skills/security/agentic.md` 第 6 節 |
| フックの静的ルールを無効にしたい | `health_check.code` から `rules` を外す |
| トレーサビリティマトリクスがずれている / ブランチのマージ後 | `python3 <plugin>/scripts/trace_check.py rebuild` で差分を確認 → `--write`; `check` で欠落を確認; `chain <ID>` で影響を確認 |
| 顧客が Excel を必要としている | `/sdlc-builder:export <file.md>` → `.xlsx`。画面 / 図は Excel のセルで再描画、または `office.drawing: handoff` で Claude in Excel に描かせる。プロジェクトの Excel テンプレート: `office.template_dir`(既定 `.sdlc/templates/`、例 `design/screen-design.xlsx` + `.map.json`)に置く。`skills/export/map-format.md` を参照。`.md` を編集して再出力し、Excel ファイルを手で編集しない |

## B5. 文書の場所

| 種類 | ディレクトリ |
|---|---|
| 要件 | `docs/01-requirements/`(agile: `docs/backlog/`) |
| 基本設計、画面 | `docs/02-basic-design/`、`docs/02-basic-design/screens/`(agile: `docs/design/`) |
| 詳細設計 | `docs/03-detail-design/`(v-model は `docs/04-module-design/` も) |
| インクリメント(hybrid) | `docs/iterations/` |
| スプリント: 計画、リリース、振り返り(agile) | `docs/sprints/sprint-<N>/` |
| リリース | `docs/05-release/` |
| レベル別テストケース(v-model) | `test-design/00-test-plan/` … `04-unit-test/` |
| 質問、CR、ADR、議事録 | `docs/questions/`、`docs/change-requests/`、`docs/adr/`、`docs/meeting-notes/` |
| テスト計画、テストケース、報告書、バグ | `test-design/` |
| **自分の単体テスト結果** | `test-design/test-results/<自分の名前>/` — 1 人 1 ディレクトリ。共用のテスト仕様書は編集しない |
| DD の TLA+ モデル、検査結果 | `docs/03-detail-design/models/`(`*.tla`, `*.cfg`, `*.result.json`, `*.report.md`, `*.chart.mmd`) |
| セキュリティスキャン報告書 | `test-design/test-reports/security/` |
| ミューテーション報告書 | `test-design/test-reports/mutation-<レベル>-<日付>.md` |
| コード規約、ソースツリーの記述 | `docs/dev/code-conventions.md`、`docs/dev/source-tree.md` |
| 状態、設定、レビュー、メモリ | `.sdlc/` |
