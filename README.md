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

Run this command in your terminal with the [Skills CLI](https://github.com/vercel-labs/skills).

```bash
npx skills add NPJigaK/deadlock-uradori
```

To install for your user account across projects, choose your agent below instead.

<details>
<summary><strong>Claude Code</strong></summary>

```bash
npx skills add NPJigaK/deadlock-uradori -a claude-code -g
```

</details>

<details>
<summary><strong>Codex</strong></summary>

```bash
npx skills add NPJigaK/deadlock-uradori -a codex -g
```

Alternatively, paste this into Codex to use its built-in skill installer.

```text
$skill-installer https://github.com/NPJigaK/deadlock-uradori/tree/main/skills/deadlock-uradori
```

</details>

<details>
<summary><strong>Gemini CLI</strong></summary>

```bash
npx skills add NPJigaK/deadlock-uradori -a gemini-cli -g
```

</details>

### Manual installation

[Download the latest ZIP](https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip), extract it, and copy the entire `deadlock-uradori` folder containing `SKILL.md` into your agent’s skills directory.

Examples of personal skills directories for agents that support Agent Skills and public web search:

| Agent | Skills directory |
| --- | --- |
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.agents/skills/` |
| Gemini CLI | `~/.gemini/skills/` |

For other agents, follow their official installation instructions. If your agent accepts a file path, point it to [SKILL.md](skills/deadlock-uradori/SKILL.md) and keep the folder intact.

> [!NOTE]
> The commands above install from `main`, which may include unreleased changes. The ZIP contains the latest official release.

## Usage

1. Ask the host to use `deadlock-uradori` in your preferred language. Mention the patch, mode or hero if it affects your decision. By default the skill investigates the currently playable game.
2. For open research, ask for a counterexample, an overlooked interaction or an original testable strategy. The host can pursue new questions and inspect footage when its tools allow. Missing access and unverified ideas should remain visible in the answer.

The host can research public sources and track evidence without Python. **The optional evidence tools require Python 3.12 or later.** They use the standard library. Subtitle and PDF extraction may need additional tools. The skill includes the imozuru modules it uses. You do not need a separate imozuru installation, a game account or a private replay.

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
