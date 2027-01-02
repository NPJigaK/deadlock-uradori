# Deadlock Uradori

[![Agent Skill](https://img.shields.io/badge/Agent-Skill-24292f)](skills/deadlock-uradori/SKILL.md)
[![English](https://img.shields.io/badge/English-0969da)](README.md)
[![日本語](https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-0969da)](README.ja.md)
[![SkillSpector scan](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml/badge.svg?branch=main)](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml?query=branch%3Amain)
[![Latest Release](https://img.shields.io/github/v/release/NPJigaK/deadlock-uradori?label=Latest%20Release)](https://github.com/NPJigaK/deadlock-uradori/releases/latest)

[ZIPをダウンロード](https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip)

**Valve の Deadlock を調べるための Agent Skill です。** 何が使えるか、どんな場面で失敗するか、見過ごされている手はないか。最初に見つけた情報から原典や反例をたどり、試合中の判断を変える手がかりを探します。

名前の「裏取り」には、対戦相手の背後を取ることと、情報の裏付けを確かめることの二つの意味を込めています。

> [!TIP]
> Uradori は試合データを取得し、勝率などの統計を算出するため、**ローカルで動くAIエージェント**の利用をおすすめします。
> より精度の高い回答を得るには、**長い文脈を扱える推論モデル**もおすすめです。

## ベンチマーク

SkillsBench の評価方式を参考に、Codex 上の GPT-5.6 Luna（推論強度 high）で Uradori の有無を比較しました。

| 指標 | Web検索のみ | Web検索 ＋ Uradori |
| --- | ---: | ---: |
| **引用元の実閲覧率** | 60.0% | **98.6%** |
| **引用元を一つも開かなかった回答** | 30% | **0%** |
| 引用元をすべて開いた回答 | 55.0% | 97.5% |
| 正答率 | 97.5% | 100% |
| 根拠の網羅率 | 99.2% | 100% |
| 裏付けのない断定を含む回答 | 20.0% | 12.5% |
| 回答時間の中央値 | 38.9秒 | 50.0秒 |

## AIチャットで試す

質問をコピーして、お好きなAIエージェントで試せます。最初の2問はリンクからも開けます。

### ラッシュのウルトを避けたい

```text
ラッシュのウルトで毎回投げられる。どう避ければいい？ 対策アイテムを1つ買うなら何がおすすめ？

このスキルを使ってね。
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-1] · [Claude][try-claude-1] · [Grok][try-grok-1]

### スタンの原因を知りたい

```text
ヴィンディクタのウルトを食らうたびにスタンした。技自体の効果なの？ アイテムや別の攻撃とどう見分ける？

このスキルを使ってね。
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-2] · [Claude][try-claude-2] · [Grok][try-grok-2]

### 試合をどこから見返すか決めたい（ローカル環境推奨）

```text
試合ID 145451153。両チームのソウル差が一番大きく動いたのは何分から何分？ 誰の視点で見返すといい？

このスキルを使ってね。
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

## インストール方法

公開Webを検索できる Agent Skills 対応の環境で、次のいずれかの方法を選んでください。

### Skills CLI

ターミナルで次のコマンドを実行し、[Skills CLI](https://github.com/vercel-labs/skills#skills) の案内に従ってください。

```bash
npx skills add NPJigaK/deadlock-uradori
```

### 手動インストール

[最新版のZIPをダウンロード](https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip)して展開し、直下に `SKILL.md` がある `deadlock-uradori` フォルダを丸ごとお使いのエージェントのスキル配置先にコピーします。

| AIエージェント | スキル配置先 |
| --- | --- |
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.agents/skills/` |
| Gemini CLI | `~/.gemini/skills/` |

ほかの Agent Skills 対応 AI エージェントでも導入可能です。それぞれの公式の導入手順に従ってください。

## 使い方

1. 「`deadlock-uradori` を使って」と添え、好きな言語で質問します。特定のパッチ、モード、ヒーローが前提なら併記してください。指定がなければ、現在プレイできる内容を優先します。
2. 気になる答えが返ってきたら「そのアイテムを買う前に、立ち位置だけで避ける方法はある？」のように条件を変えて聞けます。映像を確認できる環境では実演も追い、確認できたことと仮説を分けて伝えます。

Python がなくても、エージェントが公開情報を調べ、根拠を記録できます。**原文照合などの補助ツールには Python 3.12 以上が必要です。** 標準ライブラリで動作しますが、字幕やPDFの抽出には追加ツールが必要な場合があります。必要な imozuru のモジュールは同梱しています。別途の imozuru 導入、ゲームのアカウント、非公開リプレイは不要です。

「ラットキングの手榴弾でまとめて敵を巻き込みたい。爆発範囲を広げるビルドを作って、買う順番とインポートコードも教えて」と頼めます。公開ビルドを調整するならヒーロー名とビルドIDを添えて「旗をもっと頻繁に使いたい。コンプレッサーだけ旗に付けて、ほかの付与先はそのまま」と指定できます。Python が使える環境では[ゲーム用のビルド](skills/deadlock-uradori/references/build.md)を手元で生成し、保存前にゲーム内で付与先を確認できます。

上の試合 ID は、通常モードの公開ランク試合の一例です。同じ条件の別の試合 ID でも、記録から[見返す時間帯とヒーロー](skills/deadlock-uradori/references/matches.md#find-a-time-and-perspective-to-review)を絞れます。リプレイを再生できるかどうかは別途確認してください。

同じ試合で「15〜20分に中立クリープを一番多く倒した人が、純資産も一番増えてた？」と聞くと、[12人の変化を比較](skills/deadlock-uradori/references/matches.md#compare-heroes-in-one-interval)できます。「その間にビリーは誰を倒した？」と続けると、[個人の試合記録](skills/deadlock-uradori/references/matches.md#one-heros-timeline)から時刻と相手を調べ、死亡明細と累計が食い違う場合は両方を示します。

## 見落としの報告を歓迎します

[Issue](https://github.com/NPJigaK/deadlock-uradori/issues) に質問、対象時期やパッチ、見落とした点、公開情報のリンクや架空の再現例をお寄せください。失敗した検索、現地語の通称、たどり着けなかった資料、誤った前提も重要な手がかりです。個人のアカウント情報、試合履歴、認証情報、調査ログの全文、非公開の映像は含めないでください。

一般の貢献は Issue や独立した検証報告を中心に受け付けます。別途の許諾がない限り、Uradori の改変版やパッチの送付はお控えください。

## ライセンスと出典

Copyright © 2026 NPJigaK。Uradori 独自部分には [PolyForm Strict License 1.0.0](LICENSE) を適用します。非商用目的での利用を認め、再配布、改変、派生物の作成を許諾していません。詳細はライセンス原文をご確認ください。

MaryCache による [imozuru の6モジュール](skills/deadlock-uradori/scripts/imozuru)は無改変で同梱し、元の [MIT ライセンス](skills/deadlock-uradori/scripts/imozuru/LICENSE)を維持しています。対象ファイルと取得した版は[出典一覧](skills/deadlock-uradori/UPSTREAM.md)に記載しています。本プロジェクトは Valve 非公式です。

[try-chatgpt-1]: https://chatgpt.com/?q=%E3%83%A9%E3%83%83%E3%82%B7%E3%83%A5%E3%81%AE%E3%82%A6%E3%83%AB%E3%83%88%E3%81%A7%E6%AF%8E%E5%9B%9E%E6%8A%95%E3%81%92%E3%82%89%E3%82%8C%E3%82%8B%E3%80%82%E3%81%A9%E3%81%86%E9%81%BF%E3%81%91%E3%82%8C%E3%81%B0%E3%81%84%E3%81%84%EF%BC%9F%20%E5%AF%BE%E7%AD%96%E3%82%A2%E3%82%A4%E3%83%86%E3%83%A0%E3%82%921%E3%81%A4%E8%B2%B7%E3%81%86%E3%81%AA%E3%82%89%E4%BD%95%E3%81%8C%E3%81%8A%E3%81%99%E3%81%99%E3%82%81%EF%BC%9F%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1&temporary-chat=true
[try-claude-1]: https://claude.ai/new?q=%E3%83%A9%E3%83%83%E3%82%B7%E3%83%A5%E3%81%AE%E3%82%A6%E3%83%AB%E3%83%88%E3%81%A7%E6%AF%8E%E5%9B%9E%E6%8A%95%E3%81%92%E3%82%89%E3%82%8C%E3%82%8B%E3%80%82%E3%81%A9%E3%81%86%E9%81%BF%E3%81%91%E3%82%8C%E3%81%B0%E3%81%84%E3%81%84%EF%BC%9F%20%E5%AF%BE%E7%AD%96%E3%82%A2%E3%82%A4%E3%83%86%E3%83%A0%E3%82%921%E3%81%A4%E8%B2%B7%E3%81%86%E3%81%AA%E3%82%89%E4%BD%95%E3%81%8C%E3%81%8A%E3%81%99%E3%81%99%E3%82%81%EF%BC%9F%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-1]: https://grok.com/?q=%E3%83%A9%E3%83%83%E3%82%B7%E3%83%A5%E3%81%AE%E3%82%A6%E3%83%AB%E3%83%88%E3%81%A7%E6%AF%8E%E5%9B%9E%E6%8A%95%E3%81%92%E3%82%89%E3%82%8C%E3%82%8B%E3%80%82%E3%81%A9%E3%81%86%E9%81%BF%E3%81%91%E3%82%8C%E3%81%B0%E3%81%84%E3%81%84%EF%BC%9F%20%E5%AF%BE%E7%AD%96%E3%82%A2%E3%82%A4%E3%83%86%E3%83%A0%E3%82%921%E3%81%A4%E8%B2%B7%E3%81%86%E3%81%AA%E3%82%89%E4%BD%95%E3%81%8C%E3%81%8A%E3%81%99%E3%81%99%E3%82%81%EF%BC%9F%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-chatgpt-2]: https://chatgpt.com/?q=%E3%83%B4%E3%82%A3%E3%83%B3%E3%83%87%E3%82%A3%E3%82%AF%E3%82%BF%E3%81%AE%E3%82%A6%E3%83%AB%E3%83%88%E3%82%92%E9%A3%9F%E3%82%89%E3%81%86%E3%81%9F%E3%81%B3%E3%81%AB%E3%82%B9%E3%82%BF%E3%83%B3%E3%81%97%E3%81%9F%E3%80%82%E6%8A%80%E8%87%AA%E4%BD%93%E3%81%AE%E5%8A%B9%E6%9E%9C%E3%81%AA%E3%81%AE%EF%BC%9F%20%E3%82%A2%E3%82%A4%E3%83%86%E3%83%A0%E3%82%84%E5%88%A5%E3%81%AE%E6%94%BB%E6%92%83%E3%81%A8%E3%81%A9%E3%81%86%E8%A6%8B%E5%88%86%E3%81%91%E3%82%8B%EF%BC%9F%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1&temporary-chat=true
[try-claude-2]: https://claude.ai/new?q=%E3%83%B4%E3%82%A3%E3%83%B3%E3%83%87%E3%82%A3%E3%82%AF%E3%82%BF%E3%81%AE%E3%82%A6%E3%83%AB%E3%83%88%E3%82%92%E9%A3%9F%E3%82%89%E3%81%86%E3%81%9F%E3%81%B3%E3%81%AB%E3%82%B9%E3%82%BF%E3%83%B3%E3%81%97%E3%81%9F%E3%80%82%E6%8A%80%E8%87%AA%E4%BD%93%E3%81%AE%E5%8A%B9%E6%9E%9C%E3%81%AA%E3%81%AE%EF%BC%9F%20%E3%82%A2%E3%82%A4%E3%83%86%E3%83%A0%E3%82%84%E5%88%A5%E3%81%AE%E6%94%BB%E6%92%83%E3%81%A8%E3%81%A9%E3%81%86%E8%A6%8B%E5%88%86%E3%81%91%E3%82%8B%EF%BC%9F%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-2]: https://grok.com/?q=%E3%83%B4%E3%82%A3%E3%83%B3%E3%83%87%E3%82%A3%E3%82%AF%E3%82%BF%E3%81%AE%E3%82%A6%E3%83%AB%E3%83%88%E3%82%92%E9%A3%9F%E3%82%89%E3%81%86%E3%81%9F%E3%81%B3%E3%81%AB%E3%82%B9%E3%82%BF%E3%83%B3%E3%81%97%E3%81%9F%E3%80%82%E6%8A%80%E8%87%AA%E4%BD%93%E3%81%AE%E5%8A%B9%E6%9E%9C%E3%81%AA%E3%81%AE%EF%BC%9F%20%E3%82%A2%E3%82%A4%E3%83%86%E3%83%A0%E3%82%84%E5%88%A5%E3%81%AE%E6%94%BB%E6%92%83%E3%81%A8%E3%81%A9%E3%81%86%E8%A6%8B%E5%88%86%E3%81%91%E3%82%8B%EF%BC%9F%0A%0A%E3%81%93%E3%81%AE%E3%82%B9%E3%82%AD%E3%83%AB%E3%82%92%E4%BD%BF%E3%81%A3%E3%81%A6%E3%81%AD%E3%80%82%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
