# Deadlock Uradori

[![Agent Skill](https://img.shields.io/badge/Agent-Skill-24292f)](skills/deadlock-uradori/SKILL.md)
[![English](https://img.shields.io/badge/English-0969da)](README.md)
[![日本語](https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-0969da)](README.ja.md)
[![SkillSpector scan](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml/badge.svg?branch=main)](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml?query=branch%3Amain)
[![Latest Release](https://img.shields.io/github/v/release/NPJigaK/deadlock-uradori?label=Latest%20Release)](https://github.com/NPJigaK/deadlock-uradori/releases/latest)

[Download ZIP](https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip)

**An Agent Skill for Valve's Deadlock.** Ask what works, when it fails, or what players might have missed. Uradori follows a lead back to its source and looks for the observation that could change your next play.

*Uradori* (裏取り) can mean getting behind an opponent or checking a story against its sources.

> [!TIP]
> Since Uradori fetches match data and uses it to calculate statistics such as win rates, we recommend **an AI agent that runs on your computer**.
> For more accurate answers, we also recommend **a long-context reasoning model**.

## Benchmark

We tested GPT-5.6 Luna in Codex (high reasoning effort) with and without Uradori, using an evaluation method inspired by SkillsBench.

| Metric | Web search alone | Web search + Uradori |
| --- | ---: | ---: |
| **Share of cited pages Luna opened** | 60.0% | **98.6%** |
| **Answers where Luna opened no cited pages** | 30% | **0%** |
| Answers where Luna opened every cited page | 55.0% | 97.5% |
| Correct answers | 97.5% | 100% |
| Required facts supported by citations | 99.2% | 100% |
| Answers with at least one unsupported claim | 20.0% | 12.5% |
| Median response time | 38.9 s | 50.0 s |

## Try it in an AI chat

Copy a question into your AI agent. You can also open the first two prompts from the links below.

### Dodge Lash’s ult

```text
Lash keeps throwing me with his ult. How do I dodge it? If I buy one item to counter it, what should I get?

Please use this skill.
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-1] · [Claude][try-claude-1] · [Grok][try-grok-1]

### Find out what stunned you

```text
I got stunned every time Vindicta hit me with her ult. Does the ult itself stun? How can I tell if it was an item or another attack?

Please use this skill.
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-2] · [Claude][try-claude-2] · [Grok][try-grok-2]

### Pick a replay moment (local agent recommended)

```text
In match 145451153, when did the soul gap between the teams change the most? Whose perspective should I watch?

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
2. Try a follow-up such as “Before I can afford that item, can I dodge it just by changing where I stand?” When the host can inspect footage, it can check demonstrations and distinguish observations from possible explanations.

The host can research public sources and track evidence without Python. **The optional evidence tools require Python 3.12 or later.** They use the standard library. Subtitle and PDF extraction may need additional tools. The skill includes the imozuru modules it uses. You do not need a separate imozuru installation, a game account or a private replay.

To [create a build for import](skills/deadlock-uradori/references/build.md), try “I want to catch more enemies in Rat King’s grenade blast. Build for a larger radius and give me a purchase order and import code.” To adapt a public build, include the hero and build ID. For example, “I want my banner up more often. Move only Compress Cooldown to the banner and keep the other targets.” A host with Python can generate the code locally. Review the targets in Deadlock before saving.

The example uses a public ranked match in normal mode. You can use another match ID with the same settings to [find a time and hero to review](skills/deadlock-uradori/references/matches.md#find-a-time-and-perspective-to-review). Check replay availability separately.

In the same match, ask “From 15 to 20 minutes, did the hero with the most neutral kills also gain the most net worth?” Uradori can [compare all 12 heroes](skills/deadlock-uradori/references/matches.md#compare-heroes-in-one-interval). Follow up with “Who did Billy kill in that stretch?” The [hero timeline](skills/deadlock-uradori/references/matches.md#one-heros-timeline) shows recorded times and opponents and flags differences between the death log and cumulative stats.

## Help investigate a missed lead

[Open an issue](https://github.com/NPJigaK/deadlock-uradori/issues) with a question, the patch or time period, what was missed and a public link or synthetic reproduction. Reports of failed searches, better native-language terms, inaccessible evidence and incorrect assumptions are especially useful. Exclude private account details, game histories, credentials, raw sessions and private media.

The usual contribution route is an issue or independent test report. Please avoid submitting modified copies or patches to Uradori without separate permission.

## License and attribution

Copyright © 2026 NPJigaK. Original Uradori material is available under the [PolyForm Strict License 1.0.0](LICENSE). It permits noncommercial use and grants no permission to redistribute, modify or create derivative works. See the license for the full terms.

The six unchanged [imozuru modules](skills/deadlock-uradori/scripts/imozuru) by MaryCache retain their [MIT license](skills/deadlock-uradori/scripts/imozuru/LICENSE). [Upstream details](skills/deadlock-uradori/UPSTREAM.md) identify the exact source revision and files. This independent project is unaffiliated with Valve.

[try-chatgpt-1]: https://chatgpt.com/?q=Lash%20keeps%20throwing%20me%20with%20his%20ult.%20How%20do%20I%20dodge%20it%3F%20If%20I%20buy%20one%20item%20to%20counter%20it%2C%20what%20should%20I%20get%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1&temporary-chat=true
[try-claude-1]: https://claude.ai/new?q=Lash%20keeps%20throwing%20me%20with%20his%20ult.%20How%20do%20I%20dodge%20it%3F%20If%20I%20buy%20one%20item%20to%20counter%20it%2C%20what%20should%20I%20get%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-1]: https://grok.com/?q=Lash%20keeps%20throwing%20me%20with%20his%20ult.%20How%20do%20I%20dodge%20it%3F%20If%20I%20buy%20one%20item%20to%20counter%20it%2C%20what%20should%20I%20get%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-chatgpt-2]: https://chatgpt.com/?q=I%20got%20stunned%20every%20time%20Vindicta%20hit%20me%20with%20her%20ult.%20Does%20the%20ult%20itself%20stun%3F%20How%20can%20I%20tell%20if%20it%20was%20an%20item%20or%20another%20attack%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1&temporary-chat=true
[try-claude-2]: https://claude.ai/new?q=I%20got%20stunned%20every%20time%20Vindicta%20hit%20me%20with%20her%20ult.%20Does%20the%20ult%20itself%20stun%3F%20How%20can%20I%20tell%20if%20it%20was%20an%20item%20or%20another%20attack%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-2]: https://grok.com/?q=I%20got%20stunned%20every%20time%20Vindicta%20hit%20me%20with%20her%20ult.%20Does%20the%20ult%20itself%20stun%3F%20How%20can%20I%20tell%20if%20it%20was%20an%20item%20or%20another%20attack%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
