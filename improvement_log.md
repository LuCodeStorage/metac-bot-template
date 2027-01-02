# Weekly Self-Improvement Log

## 2026-12-23 02:13 UTC (1 patch(es))
- 予測モデルのベースレート重視と過信防止の指示をプロンプトに追加
- 数値・日付・二値予測における思考プロセスと出力精度の向上

## 2026-12-23 02:43 UTC (1 patch(es))
- 課題: Test Bot（bot-testing-area）で日付問題の DatePercentile 抽出失敗（No JSON found in the text）が発生し、実行全体が異常終了した。推論文が「既に解決済み」と結論づけると抽出を返さない指示と競合するのが一因
- 変更: 日付問題のプロンプトに「解決済みと書かず、必ずパーセンタイル表で締める」「表は最後尾に置き6行そろえる」の2行を追加（main.py に +2行のみ。無料枠ガードは不変）
- 検証: py_compile 通過、必須ガード6件の残存を確認、モック単体テスト 7/7 通過

## 2026-12-23 週次メンテナンス（Muse）
- 課題: trial/gemini-3.8-flash の Test Bot run 51233068540 が全問失敗。内訳は Gemini 503（高需要・UNAVAILABLE）と Timeout が中心で、429 は同モデルの日次無料枠上限（20/日、再試行まで約5時間）だった。前回 fdb7fd0 の DatePercentile 失敗はこの run では再発なし（DatePercentile／No JSON ともに 0件）
- 変更: main.py の `_rate_limited_acompletion` に過渡障害のみのリトライを追加（503／Timeout のみ最大2回、15秒・30秒バックオフ、各試行とも従来の5秒間隔を維持）。429・RateLimit・パース失敗は即時失敗とし、無料枠ガード（5秒間隔／predictions_per_research_report=1／_structure_output_validation_samples = 1 等）は不変
- 検証: py_compile 通過、必須ガード6件の残存を確認、モック単体テスト 11/11 通過（/tmp 配置、コミット対象外）

## 2026-12-26 03:42 UTC (1 patch(es))
- バイナリ・複数選択・数値・日付予測プロンプトにおけるベースレートの重視、過信の抑制、および外れ値への配慮（キャリブレーション強化）を指示する文言を追加

## 2026-12-30 週次メンテナンス（Muse）
- 課題: 直近の GitHub Actions は全件 success（失敗 run なし）。前回対処の DatePercentile／No JSON 失敗も、サンプル確認した直近 run ログで再発なし。障害修復は不要だったため構造改善を1件実施
- 変更: 数値・日付問題で、パーサー返却の Percentile 列を分布化する前に整える `_sort_and_enforce_monotonic_percentiles` を追加（パーセンタイル順にソート、重複は最後の値を採用、累積最大で単調非減少化）。順序崩れ・重複・P90＜P80 のような非単調な返却でも不正な分布にならないようにした。純粋なローカル処理で LLM 呼び出し回数は不変、無料枠ガード（5秒間隔／predictions_per_research_report=1／_structure_output_validation_samples = 1 等）も不変
- 検証: py_compile 通過（main.py／weekly_self_improve.py／bot_helpers.py）、必須ガード7件の残存を確認、モック単体テスト 8/8 通過（/tmp 配置、コミット対象外）

## 2027-01-02 03:57 UTC (1 patch(es))
- 数値・日付・二値予測のプロンプトにおいて、極端な確信（過信）を抑え、ベースレート（過去の傾向やステータス）へのアンカリングを強化する指示を追加しました。
- 数値予測および日付予測で、90/10信頼区間を広く取るよう注意喚起する文言を明確化しました。
