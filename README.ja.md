# Deadlock Uradori

[![SkillSpector scan](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml/badge.svg?branch=main)](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml?query=branch%3Amain)

[English](README.md) · [オフラインで試せる例](examples/demo/README.md) · [探索方針の根拠](skills/deadlock-uradori/references/theory.md)

**Valve の Deadlock を調べるための、開発中の Agent Skill です。** 何が使えるか、どんな場面で失敗するか、見過ごされている手はないか。最初に見つけた情報から原典や反例をたどり、試合中の判断を変える手がかりを探します。

名前の「裏取り」には、対戦相手の背後を取ることと、情報の裏付けを確かめることの二つの意味を込めています。

> deadlock-uradori を使って。同じ壁から2回ジャンプしているプレイヤーを見た。今のパッチでも逃げるときに使える？ 失敗例を探して、不安定なら別のルートも提案してほしい。

映像で確認できたこと、プレイヤーの報告、AIの推測を分けて、まず試す手順と失敗する条件を示します。新しい技の案には、なぜ成立しそうか、どう確かめるかも添えます。

## 使い方

1. 公開Webを検索できる Agent Skills 対応の環境で、[deadlock-uradori フォルダ](skills/deadlock-uradori)を丸ごとローカルのスキル配置先に置きます。ファイルを直接指定できる環境では、フォルダ構成を保ったまま [SKILL.md](skills/deadlock-uradori/SKILL.md) を指定します。
2. 「`deadlock-uradori` を使って」と添え、好きな言語で質問します。特定のパッチ、モード、ヒーローが前提なら併記してください。指定がなければ、現在プレイできる内容を優先します。
3. 発見を重視する場合は「通説を覆す反例を探して」「見落とされている相互作用から新しい戦術を考えて」などと依頼します。必要に応じて調査中に新しい問いを立て、映像を確認できる環境では実演も追います。確認できなかった点や未検証の考案は回答で区別します。

Python がなくても、エージェントが公開情報を調べ、根拠を記録できます。**原文照合などの補助ツールと開発用テストには Python 3.12 以上が必要です。** 標準ライブラリで動作しますが、字幕やPDFの抽出には追加ツールが必要な場合があります。必要な imozuru のモジュールは同梱しています。別途の imozuru 導入、ゲームのアカウント、非公開リプレイは不要です。

## 反例が見つかると、答えはどう変わるか

[架空の壁ジャンプの調査例](examples/demo/README.md)では、成功例から出発し、矛盾する報告や未確認の映像にたどり着きます。オフライン試験は資料を一時フォルダに作ります。リポジトリのルートで次のコマンドを実行してください。

```sh
python -B tools/check_upstream.py
python -B -m unittest discover -s tests -v
```

テストの対象は配布物と証拠の扱いです。実際の探索結果は、利用環境、情報源へのアクセス、パッチによって変わります。

## 見落としの報告を歓迎します

[Issue](https://github.com/NPJigaK/deadlock-uradori/issues) に質問、対象時期やパッチ、見落とした点、公開情報のリンクや架空の再現例をお寄せください。失敗した検索、現地語の通称、たどり着けなかった資料、誤った前提も重要な手がかりです。個人のアカウント情報、試合履歴、認証情報、調査ログの全文、非公開の映像は含めないでください。

一般の貢献は Issue や独立した検証報告を中心に受け付けます。別途の許諾がない限り、Uradori の改変版やパッチの送付はお控えください。

## ライセンスと出典

Copyright © 2026 NPJigaK。Uradori 独自部分には [PolyForm Strict License 1.0.0](LICENSE) を適用します。非商用目的での利用を認め、再配布、改変、派生物の作成を許諾していません。詳細はライセンス原文をご確認ください。

MaryCache による [imozuru の6モジュール](skills/deadlock-uradori/scripts)は無改変で同梱し、元の [MIT ライセンス](skills/deadlock-uradori/scripts/LICENSE)を維持しています。対象ファイルと取得した版は[出典一覧](skills/deadlock-uradori/UPSTREAM.md)に記載しています。本プロジェクトは Valve 非公式です。
