# Deadlock Uradori

[![SkillSpector scan](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml/badge.svg?branch=main)](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml?query=branch%3Amain)

[English](README.md) · [オフラインで試せる例](examples/demo/README.md) · [探索方針の根拠](skills/deadlock-uradori/references/theory.md)

**Valve の Deadlock を調べるための、開発中の Agent Skill です。** 何が使えるか、どんな場面で失敗するか、見過ごされている手はないか。最初に見つけた情報から原典や反例をたどり、試合中の判断を変える手がかりを探します。

名前の「裏取り」には、対戦相手の背後を取ることと、情報の裏付けを確かめることの二つの意味を込めています。

> [!TIP]
> Uradori は試合データを取得し、勝率などの統計を算出するため、**ローカルで動くAIエージェント**の利用をおすすめします。
> より精度の高い回答を得るには、**長い文脈を扱える推論モデル**もおすすめです。

## AIチャットで試す

下の質問例は、リンクから直接試すほか、コピーして**お好きなAIエージェント**でも使えます。

### 初心者向け

```text
ラッシュにボコボコにされるんだけど対策をいくつか教えて。

このスキルを使ってね。
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-1] · [Claude][try-claude-1] · [Grok][try-grok-1]

### 中級者向け

```text
ヴィンディクタにウルトを打たれて毎回スタンを喰らったんだけど何が起きた？

このスキルを使ってね。
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-2] · [Claude][try-claude-2] · [Grok][try-grok-2]

### 玄人向け

```text
裂け目をフリーで相手にGiveしたチームの勝率ってどれくらい？ 実際の試合データからGiveした回数別に試合数と勝率を集計して、もともと劣勢だったからGiveせざるを得なかった可能性も考慮して分析してほしい。

このスキルを使ってね。
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-3] · [Claude][try-claude-3] · [Grok][try-grok-3]

## 使い方

1. 公開Webを検索できる Agent Skills 対応の環境で、[deadlock-uradori フォルダ](skills/deadlock-uradori)を丸ごとローカルのスキル配置先に置きます。ファイルを直接指定できる環境では、フォルダ構成を保ったまま [SKILL.md](skills/deadlock-uradori/SKILL.md) を指定します。
2. 「`deadlock-uradori` を使って」と添え、好きな言語で質問します。特定のパッチ、モード、ヒーローが前提なら併記してください。指定がなければ、現在プレイできる内容を優先します。
3. 発見を重視する場合は「通説を覆す反例を探して」「見落とされている相互作用から新しい戦術を考えて」などと依頼します。必要に応じて調査中に新しい問いを立て、映像を確認できる環境では実演も追います。確認できなかった点や未検証の考案は回答で区別します。

Python がなくても、エージェントが公開情報を調べ、根拠を記録できます。**原文照合などの補助ツールと開発用テストには Python 3.12 以上が必要です。** 標準ライブラリで動作しますが、字幕やPDFの抽出には追加ツールが必要な場合があります。必要な imozuru のモジュールは同梱しています。別途の imozuru 導入、ゲームのアカウント、非公開リプレイは不要です。

## 反例が見つかると、答えはどう変わるか

> deadlock-uradori を使って。同じ壁から2回ジャンプしているプレイヤーを見た。今のパッチでも逃げるときに使える？ 失敗例を探して、不安定なら別のルートも提案してほしい。

映像で確認できたこと、プレイヤーの報告、AIの推測を分けて、まず試す手順と失敗する条件を示します。新しい技の案には、なぜ成立しそうか、どう確かめるかも添えます。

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

[try-chatgpt-1]: https://chatgpt.com/?q=%E3%83%A9%E3%83%83%E3%82%B7%E3%83%A5%E3%81%AB%E3%83%9C%E3%82%B3%E3%83%9C%E3%82%B3%E3%81%AB%E3%81%95%E3%82%8C%E3%82%8B%E3%82%93%E3%81%A0%E3%81%91%E3%81%A9%E5%AF%BE%E7%AD%96%E3%82%92%E3%81%84%E3%81%8F%E3%81%A4%E3%81%8B%E6%95%99%E3%81%88%E3%81%A6%E3%80%82%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1&temporary-chat=true
[try-claude-1]: https://claude.ai/new?q=%E3%83%A9%E3%83%83%E3%82%B7%E3%83%A5%E3%81%AB%E3%83%9C%E3%82%B3%E3%83%9C%E3%82%B3%E3%81%AB%E3%81%95%E3%82%8C%E3%82%8B%E3%82%93%E3%81%A0%E3%81%91%E3%81%A9%E5%AF%BE%E7%AD%96%E3%82%92%E3%81%84%E3%81%8F%E3%81%A4%E3%81%8B%E6%95%99%E3%81%88%E3%81%A6%E3%80%82%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-1]: https://grok.com/?q=%E3%83%A9%E3%83%83%E3%82%B7%E3%83%A5%E3%81%AB%E3%83%9C%E3%82%B3%E3%83%9C%E3%82%B3%E3%81%AB%E3%81%95%E3%82%8C%E3%82%8B%E3%82%93%E3%81%A0%E3%81%91%E3%81%A9%E5%AF%BE%E7%AD%96%E3%82%92%E3%81%84%E3%81%8F%E3%81%A4%E3%81%8B%E6%95%99%E3%81%88%E3%81%A6%E3%80%82%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-chatgpt-2]: https://chatgpt.com/?q=%E3%83%B4%E3%82%A3%E3%83%B3%E3%83%87%E3%82%A3%E3%82%AF%E3%82%BF%E3%81%AB%E3%82%A6%E3%83%AB%E3%83%88%E3%82%92%E6%89%93%E3%81%9F%E3%82%8C%E3%81%A6%E6%AF%8E%E5%9B%9E%E3%82%B9%E3%82%BF%E3%83%B3%E3%82%92%E5%96%B0%E3%82%89%E3%81%A3%E3%81%9F%E3%82%93%E3%81%A0%E3%81%91%E3%81%A9%E4%BD%95%E3%81%8C%E8%B5%B7%E3%81%8D%E3%81%9F%EF%BC%9F%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1&temporary-chat=true
[try-claude-2]: https://claude.ai/new?q=%E3%83%B4%E3%82%A3%E3%83%B3%E3%83%87%E3%82%A3%E3%82%AF%E3%82%BF%E3%81%AB%E3%82%A6%E3%83%AB%E3%83%88%E3%82%92%E6%89%93%E3%81%9F%E3%82%8C%E3%81%A6%E6%AF%8E%E5%9B%9E%E3%82%B9%E3%82%BF%E3%83%B3%E3%82%92%E5%96%B0%E3%82%89%E3%81%A3%E3%81%9F%E3%82%93%E3%81%A0%E3%81%91%E3%81%A9%E4%BD%95%E3%81%8C%E8%B5%B7%E3%81%8D%E3%81%9F%EF%BC%9F%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-2]: https://grok.com/?q=%E3%83%B4%E3%82%A3%E3%83%B3%E3%83%87%E3%82%A3%E3%82%AF%E3%82%BF%E3%81%AB%E3%82%A6%E3%83%AB%E3%83%88%E3%82%92%E6%89%93%E3%81%9F%E3%82%8C%E3%81%A6%E6%AF%8E%E5%9B%9E%E3%82%B9%E3%82%BF%E3%83%B3%E3%82%92%E5%96%B0%E3%82%89%E3%81%A3%E3%81%9F%E3%82%93%E3%81%A0%E3%81%91%E3%81%A9%E4%BD%95%E3%81%8C%E8%B5%B7%E3%81%8D%E3%81%9F%EF%BC%9F%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-chatgpt-3]: https://chatgpt.com/?q=%E8%A3%82%E3%81%91%E7%9B%AE%E3%82%92%E3%83%95%E3%83%AA%E3%83%BC%E3%81%A7%E7%9B%B8%E6%89%8B%E3%81%ABGive%E3%81%97%E3%81%9F%E3%83%81%E3%83%BC%E3%83%A0%E3%81%AE%E5%8B%9D%E7%8E%87%E3%81%A3%E3%81%A6%E3%81%A9%E3%82%8C%E3%81%8F%E3%82%89%E3%81%84%EF%BC%9F%20%E5%AE%9F%E9%9A%9B%E3%81%AE%E8%A9%A6%E5%90%88%E3%83%87%E3%83%BC%E3%82%BF%E3%81%8B%E3%82%89Give%E3%81%97%E3%81%9F%E5%9B%9E%E6%95%B0%E5%88%A5%E3%81%AB%E8%A9%A6%E5%90%88%E6%95%B0%E3%81%A8%E5%8B%9D%E7%8E%87%E3%82%92%E9%9B%86%E8%A8%88%E3%81%97%E3%81%A6%E3%80%81%E3%82%82%E3%81%A8%E3%82%82%E3%81%A8%E5%8A%A3%E5%8B%A2%E3%81%A0%E3%81%A3%E3%81%9F%E3%81%8B%E3%82%89Give%E3%81%9B%E3%81%96%E3%82%8B%E3%82%92%E5%BE%97%E3%81%AA%E3%81%8B%E3%81%A3%E3%81%9F%E5%8F%AF%E8%83%BD%E6%80%A7%E3%82%82%E8%80%83%E6%85%AE%E3%81%97%E3%81%A6%E5%88%86%E6%9E%90%E3%81%97%E3%81%A6%E3%81%BB%E3%81%97%E3%81%84%E3%80%82%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1&temporary-chat=true
[try-claude-3]: https://claude.ai/new?q=%E8%A3%82%E3%81%91%E7%9B%AE%E3%82%92%E3%83%95%E3%83%AA%E3%83%BC%E3%81%A7%E7%9B%B8%E6%89%8B%E3%81%ABGive%E3%81%97%E3%81%9F%E3%83%81%E3%83%BC%E3%83%A0%E3%81%AE%E5%8B%9D%E7%8E%87%E3%81%A3%E3%81%A6%E3%81%A9%E3%82%8C%E3%81%8F%E3%82%89%E3%81%84%EF%BC%9F%20%E5%AE%9F%E9%9A%9B%E3%81%AE%E8%A9%A6%E5%90%88%E3%83%87%E3%83%BC%E3%82%BF%E3%81%8B%E3%82%89Give%E3%81%97%E3%81%9F%E5%9B%9E%E6%95%B0%E5%88%A5%E3%81%AB%E8%A9%A6%E5%90%88%E6%95%B0%E3%81%A8%E5%8B%9D%E7%8E%87%E3%82%92%E9%9B%86%E8%A8%88%E3%81%97%E3%81%A6%E3%80%81%E3%82%82%E3%81%A8%E3%82%82%E3%81%A8%E5%8A%A3%E5%8B%A2%E3%81%A0%E3%81%A3%E3%81%9F%E3%81%8B%E3%82%89Give%E3%81%9B%E3%81%96%E3%82%8B%E3%82%92%E5%BE%97%E3%81%AA%E3%81%8B%E3%81%A3%E3%81%9F%E5%8F%AF%E8%83%BD%E6%80%A7%E3%82%82%E8%80%83%E6%85%AE%E3%81%97%E3%81%A6%E5%88%86%E6%9E%90%E3%81%97%E3%81%A6%E3%81%BB%E3%81%97%E3%81%84%E3%80%82%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-3]: https://grok.com/?q=%E8%A3%82%E3%81%91%E7%9B%AE%E3%82%92%E3%83%95%E3%83%AA%E3%83%BC%E3%81%A7%E7%9B%B8%E6%89%8B%E3%81%ABGive%E3%81%97%E3%81%9F%E3%83%81%E3%83%BC%E3%83%A0%E3%81%AE%E5%8B%9D%E7%8E%87%E3%81%A3%E3%81%A6%E3%81%A9%E3%82%8C%E3%81%8F%E3%82%89%E3%81%84%EF%BC%9F%20%E5%AE%9F%E9%9A%9B%E3%81%AE%E8%A9%A6%E5%90%88%E3%83%87%E3%83%BC%E3%82%BF%E3%81%8B%E3%82%89Give%E3%81%97%E3%81%9F%E5%9B%9E%E6%95%B0%E5%88%A5%E3%81%AB%E8%A9%A6%E5%90%88%E6%95%B0%E3%81%A8%E5%8B%9D%E7%8E%87%E3%82%92%E9%9B%86%E8%A8%88%E3%81%97%E3%81%A6%E3%80%81%E3%82%82%E3%81%A8%E3%82%82%E3%81%A8%E5%8A%A3%E5%8B%A2%E3%81%A0%E3%81%A3%E3%81%9F%E3%81%8B%E3%82%89Give%E3%81%9B%E3%81%96%E3%82%8B%E3%82%92%E5%BE%97%E3%81%AA%E3%81%8B%E3%81%A3%E3%81%9F%E5%8F%AF%E8%83%BD%E6%80%A7%E3%82%82%E8%80%83%E6%85%AE%E3%81%97%E3%81%A6%E5%88%86%E6%9E%90%E3%81%97%E3%81%A6%E3%81%BB%E3%81%97%E3%81%84%E3%80%82%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
