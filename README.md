# Deadlock Uradori

[![SkillSpector scan](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml/badge.svg?branch=main)](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml?query=branch%3Amain)

[日本語](README.ja.md) · [Try the offline example](examples/demo/README.md) · [Why Uradori searches this way](skills/deadlock-uradori/references/theory.md)

**An experimental Agent Skill for Valve's Deadlock.** Ask what works, when it fails, or what players might have missed. Uradori follows a lead back to its source and looks for the observation that could change your next play.

*Uradori* (裏取り) can mean getting behind an opponent or checking a story against its sources.

> [!TIP]
> Since Uradori fetches match data and uses it to calculate statistics such as win rates, we recommend **an AI agent that runs on your computer**.
> For more accurate answers, we also recommend **a long-context reasoning model**.

## Try it in an AI chat

Try any example below using its links, or copy the prompt into **your favorite AI agent**.

### Beginner

```text
I keep getting wrecked by Lash. What are a few ways to counter him?

Please use this skill.
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-1] · [Claude][try-claude-1] · [Grok][try-grok-1]

### Intermediate

```text
Every time Vindicta hit me with her ult, I got stunned. What was going on?

Please use this skill.
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-2] · [Claude][try-claude-2] · [Grok][try-grok-2]

### Expert

```text
How often do teams win when they give up a Rift uncontested? Use real match data to show the match count and win rate by number of Rifts conceded without a fight. In your analysis, account for the possibility that teams were already behind and had little choice but to give up the Rift.

Please use this skill.
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-3] · [Claude][try-claude-3] · [Grok][try-grok-3]

## Use the skill

1. Use an Agent Skills host with public web search. Copy the entire [deadlock-uradori folder](skills/deadlock-uradori) into the host's local skills directory, or point the host at [SKILL.md](skills/deadlock-uradori/SKILL.md). Keep the folder contents together.
2. Ask the host to use `deadlock-uradori` in your preferred language. Mention the patch, mode or hero if it affects your decision. By default the skill investigates the currently playable game.
3. For open research, ask for a counterexample, an overlooked interaction or an original testable strategy. The host can pursue new questions and inspect footage when its tools allow. Missing access and unverified ideas should remain visible in the answer.

The host can research public sources and track evidence without Python. **The optional evidence tools and development tests require Python 3.12 or later.** They use the standard library. Subtitle and PDF extraction may need additional tools. The skill includes the imozuru modules it uses. You do not need a separate imozuru installation, a game account or a private replay.

## See what a counterexample changes

> Use deadlock-uradori. I saw a player jump from the same wall twice. Can I count on it to escape? Check the current patch, find a failed attempt and suggest another route if the trick is unreliable.

A useful answer distinguishes what the footage shows, what the player reported and what the agent inferred. It gives you a first choice, a failure condition and a way to test a promising alternative.

The [fictional wall-jump investigation](examples/demo/README.md) goes from a successful attempt to a contradictory report and a missing clip. The offline test builds the evidence in a temporary directory. From this repository's root, run the following commands.

```sh
python -B tools/check_upstream.py
python -B -m unittest discover -s tests -v
```

The tests check the distributed files and how the tools handle evidence. Live research depends on the host, available sources and patch.

## Help investigate a missed lead

[Open an issue](https://github.com/NPJigaK/deadlock-uradori/issues) with a question, the patch or time period, what was missed and a public link or synthetic reproduction. Reports of failed searches, better native-language terms, inaccessible evidence and incorrect assumptions are especially useful. Exclude private account details, game histories, credentials, raw sessions and private media.

The usual contribution route is an issue or independent test report. Please avoid submitting modified copies or patches to Uradori without separate permission.

## License and attribution

Copyright © 2026 NPJigaK. Original Uradori material is available under the [PolyForm Strict License 1.0.0](LICENSE). It permits noncommercial use and grants no permission to redistribute, modify or create derivative works. See the license for the full terms.

The six unchanged [imozuru modules](skills/deadlock-uradori/scripts) by MaryCache retain their [MIT license](skills/deadlock-uradori/scripts/LICENSE). [Upstream details](skills/deadlock-uradori/UPSTREAM.md) identify the exact source revision and files. This independent project is unaffiliated with Valve.

[try-chatgpt-1]: https://chatgpt.com/?q=I%20keep%20getting%20wrecked%20by%20Lash.%20What%20are%20a%20few%20ways%20to%20counter%20him%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1&temporary-chat=true
[try-claude-1]: https://claude.ai/new?q=I%20keep%20getting%20wrecked%20by%20Lash.%20What%20are%20a%20few%20ways%20to%20counter%20him%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-1]: https://grok.com/?q=I%20keep%20getting%20wrecked%20by%20Lash.%20What%20are%20a%20few%20ways%20to%20counter%20him%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-chatgpt-2]: https://chatgpt.com/?q=Every%20time%20Vindicta%20hit%20me%20with%20her%20ult%2C%20I%20got%20stunned.%20What%20was%20going%20on%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1&temporary-chat=true
[try-claude-2]: https://claude.ai/new?q=Every%20time%20Vindicta%20hit%20me%20with%20her%20ult%2C%20I%20got%20stunned.%20What%20was%20going%20on%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-2]: https://grok.com/?q=Every%20time%20Vindicta%20hit%20me%20with%20her%20ult%2C%20I%20got%20stunned.%20What%20was%20going%20on%3F%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-chatgpt-3]: https://chatgpt.com/?q=How%20often%20do%20teams%20win%20when%20they%20give%20up%20a%20Rift%20uncontested%3F%20Use%20real%20match%20data%20to%20show%20the%20match%20count%20and%20win%20rate%20by%20number%20of%20Rifts%20conceded%20without%20a%20fight.%20In%20your%20analysis%2C%20account%20for%20the%20possibility%20that%20teams%20were%20already%20behind%20and%20had%20little%20choice%20but%20to%20give%20up%20the%20Rift.%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1&temporary-chat=true
[try-claude-3]: https://claude.ai/new?q=How%20often%20do%20teams%20win%20when%20they%20give%20up%20a%20Rift%20uncontested%3F%20Use%20real%20match%20data%20to%20show%20the%20match%20count%20and%20win%20rate%20by%20number%20of%20Rifts%20conceded%20without%20a%20fight.%20In%20your%20analysis%2C%20account%20for%20the%20possibility%20that%20teams%20were%20already%20behind%20and%20had%20little%20choice%20but%20to%20give%20up%20the%20Rift.%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-3]: https://grok.com/?q=How%20often%20do%20teams%20win%20when%20they%20give%20up%20a%20Rift%20uncontested%3F%20Use%20real%20match%20data%20to%20show%20the%20match%20count%20and%20win%20rate%20by%20number%20of%20Rifts%20conceded%20without%20a%20fight.%20In%20your%20analysis%2C%20account%20for%20the%20possibility%20that%20teams%20were%20already%20behind%20and%20had%20little%20choice%20but%20to%20give%20up%20the%20Rift.%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
