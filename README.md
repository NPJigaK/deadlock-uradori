# Deadlock Uradori

[![Agent Skill](https://img.shields.io/badge/Agent-Skill-24292f)](skills/deadlock-uradori/SKILL.md)
[![English](https://img.shields.io/badge/English-0969da)](README.md)
[![日本語](https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-0969da)](README.ja.md)
[![SkillSpector scan](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml/badge.svg?branch=main)](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml?query=branch%3Amain)
[![Latest Release](https://img.shields.io/github/v/release/NPJigaK/deadlock-uradori?label=Latest%20Release)](https://github.com/NPJigaK/deadlock-uradori/releases/latest)

[Download ZIP](https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip) · [Why Uradori searches this way](skills/deadlock-uradori/references/theory.md)

**An Agent Skill for Valve's Deadlock.** Ask what works, when it fails, or what players might have missed. Uradori follows a lead back to its source and looks for the observation that could change your next play.

*Uradori* (裏取り) can mean getting behind an opponent or checking a story against its sources.

> [!TIP]
> Since Uradori fetches match data and uses it to calculate statistics such as win rates, we recommend **an AI agent that runs on your computer**.
> For more accurate answers, we also recommend **a long-context reasoning model**.

## Try it in an AI chat

Copy any prompt below into **your favorite AI agent**. You can also try the beginner and intermediate examples directly from the links.

### Beginner example

```text
I keep getting wrecked by Lash. What are a few ways to counter him?

Please use this skill.
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-1] · [Claude][try-claude-1] · [Grok][try-grok-1]

### Intermediate example

```text
Every time Vindicta hit me with her ult, I got stunned. What was going on?

Please use this skill.
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-2] · [Claude][try-claude-2] · [Grok][try-grok-2]

### Advanced example (local environment recommended)

```text
How much does a team's win rate change depending on how many Rifts they give up uncontested?
Can you check the stats for matches at Phantom rank and above?
Should a team that's behind always fight for the Rift?

Please use this skill.
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

## Installation

Choose one method for an Agent Skills host with public web search.

### Skills CLI

Run the following command in your terminal and follow the [Skills CLI](https://github.com/vercel-labs/skills#skills) prompts.

```bash
npx skills add NPJigaK/deadlock-uradori
```

### Manual installation

[Download the latest ZIP](https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip), extract it, and copy the entire `deadlock-uradori` folder containing `SKILL.md` into your agent’s skills directory.

| Agent | Skills directory |
| --- | --- |
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.agents/skills/` |
| Gemini CLI | `~/.gemini/skills/` |

You can also install Uradori in other AI agents that support Agent Skills. Follow the official installation instructions for your agent.

## Usage

1. Ask the host to use `deadlock-uradori` in your preferred language. Mention the patch, mode or hero if it affects your decision. By default the skill investigates the currently playable game.
2. For open research, ask for a counterexample, an overlooked interaction or an original testable strategy. The host can pursue new questions and inspect footage when its tools allow. Missing access and unverified ideas should remain visible in the answer.

The host can research public sources and track evidence without Python. **The optional evidence tools require Python 3.12 or later.** They use the standard library. Subtitle and PDF extraction may need additional tools. The skill includes the imozuru modules it uses. You do not need a separate imozuru installation, a game account or a private replay.

To [create a build for import](skills/deadlock-uradori/references/build.md), try “Start from scratch with Rat King. Widen the grenade blast, shorten the banner cooldown and give me an import code and purchase costs.” To adapt a public build, include the hero, build ID and any specific change, such as “Move Compress Cooldown to the banner and keep the other targets.” A host with Python can generate the code locally. Review the suggested targets in Deadlock before saving.

For a public ranked match, give the match ID and hero name. Try “After 20 minutes, who did Graves kill, who killed her, and how much did her net worth change?” The [hero timeline](skills/deadlock-uradori/references/matches.md#one-heros-timeline) shows recorded times and flags differences between the death log and cumulative stats.

To choose a hero to watch, [compare all 12 heroes](skills/deadlock-uradori/references/matches.md#compare-heroes-in-one-interval) between consecutive samples. Try “From 15 to 20 minutes, who gained the most net worth? Did they also kill the most neutrals?”

## Help investigate a missed lead

[Open an issue](https://github.com/NPJigaK/deadlock-uradori/issues) with a question, the patch or time period, what was missed and a public link or synthetic reproduction. Reports of failed searches, better native-language terms, inaccessible evidence and incorrect assumptions are especially useful. Exclude private account details, game histories, credentials, raw sessions and private media.

The usual contribution route is an issue or independent test report. Please avoid submitting modified copies or patches to Uradori without separate permission.

## License and attribution

Copyright © 2026 NPJigaK. Original Uradori material is available under the [PolyForm Strict License 1.0.0](LICENSE). It permits noncommercial use and grants no permission to redistribute, modify or create derivative works. See the license for the full terms.

The six unchanged [imozuru modules](skills/deadlock-uradori/scripts/imozuru) by MaryCache retain their [MIT license](skills/deadlock-uradori/scripts/imozuru/LICENSE). [Upstream details](skills/deadlock-uradori/UPSTREAM.md) identify the exact source revision and files. This independent project is unaffiliated with Valve.

[try-chatgpt-1]: https://chatgpt.com/?q=I%20keep%20getting%20wrecked%20by%20Lash.%20What%20are%20a%20few%20ways%20to%20counter%20him%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1&temporary-chat=true
[try-claude-1]: https://claude.ai/new?q=I%20keep%20getting%20wrecked%20by%20Lash.%20What%20are%20a%20few%20ways%20to%20counter%20him%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-1]: https://grok.com/?q=I%20keep%20getting%20wrecked%20by%20Lash.%20What%20are%20a%20few%20ways%20to%20counter%20him%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-chatgpt-2]: https://chatgpt.com/?q=Every%20time%20Vindicta%20hit%20me%20with%20her%20ult%2C%20I%20got%20stunned.%20What%20was%20going%20on%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1&temporary-chat=true
[try-claude-2]: https://claude.ai/new?q=Every%20time%20Vindicta%20hit%20me%20with%20her%20ult%2C%20I%20got%20stunned.%20What%20was%20going%20on%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-2]: https://grok.com/?q=Every%20time%20Vindicta%20hit%20me%20with%20her%20ult%2C%20I%20got%20stunned.%20What%20was%20going%20on%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
