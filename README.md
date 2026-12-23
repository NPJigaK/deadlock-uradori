# Deadlock Uradori

[![SkillSpector scan](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml/badge.svg?branch=main)](https://github.com/NPJigaK/deadlock-uradori/actions/workflows/skillspector.yml?query=branch%3Amain)

[日本語](README.ja.md) · [Try the offline example](examples/demo/README.md) · [Why Uradori searches this way](skills/deadlock-uradori/references/theory.md)

**An experimental Agent Skill for Valve's Deadlock.** Ask what works, when it fails, or what players might have missed. Uradori follows a lead back to its source and looks for the observation that could change your next play.

*Uradori* (裏取り) can mean getting behind an opponent or checking a story against its sources.

## Try it in an AI chat

### Beginner

```text
Which heroes should I learn to climb solo in Deadlock this season?
Based on what changed since last season, give me three beginner-friendly picks and explain why.

Please use this skill.
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-1] · [Claude][try-claude-1] · [Grok][try-grok-1]

### Intermediate

```text
I win my lane in Deadlock but fall behind on souls by midgame.
Find examples from recent high-rank matches that show when to join a teamfight and when to keep pushing.

Please use this skill.
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-2] · [Claude][try-claude-2] · [Grok][try-grok-2]

### Expert

```text
How can I steal Rejuvenator in Deadlock when the enemy is about to finish Mid Boss?
Find an overlooked ability and item combo for the current patch. Walk me through the entry, steal and escape, including what could shut it down.

Please use this skill.
https://github.com/NPJigaK/deadlock-uradori/releases/latest/download/deadlock-uradori.zip
```

[ChatGPT][try-chatgpt-3] · [Claude][try-claude-3] · [Grok][try-grok-3]

You can also paste any of these prompts into your favorite AI agent.

> [!TIP]
> **For best results, use an AI agent running on your computer.**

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

[try-chatgpt-1]: https://chatgpt.com/?q=Which%20heroes%20should%20I%20learn%20to%20climb%20solo%20in%20Deadlock%20this%20season%3F%0ABased%20on%20what%20changed%20since%20last%20season%2C%20give%20me%20three%20beginner-friendly%20picks%20and%20explain%20why.%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1
[try-claude-1]: https://claude.ai/new?q=Which%20heroes%20should%20I%20learn%20to%20climb%20solo%20in%20Deadlock%20this%20season%3F%0ABased%20on%20what%20changed%20since%20last%20season%2C%20give%20me%20three%20beginner-friendly%20picks%20and%20explain%20why.%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-1]: https://grok.com/?q=Which%20heroes%20should%20I%20learn%20to%20climb%20solo%20in%20Deadlock%20this%20season%3F%0ABased%20on%20what%20changed%20since%20last%20season%2C%20give%20me%20three%20beginner-friendly%20picks%20and%20explain%20why.%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-chatgpt-2]: https://chatgpt.com/?q=I%20win%20my%20lane%20in%20Deadlock%20but%20fall%20behind%20on%20souls%20by%20midgame.%0AFind%20examples%20from%20recent%20high-rank%20matches%20that%20show%20when%20to%20join%20a%20teamfight%20and%20when%20to%20keep%20pushing.%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1
[try-claude-2]: https://claude.ai/new?q=I%20win%20my%20lane%20in%20Deadlock%20but%20fall%20behind%20on%20souls%20by%20midgame.%0AFind%20examples%20from%20recent%20high-rank%20matches%20that%20show%20when%20to%20join%20a%20teamfight%20and%20when%20to%20keep%20pushing.%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-2]: https://grok.com/?q=I%20win%20my%20lane%20in%20Deadlock%20but%20fall%20behind%20on%20souls%20by%20midgame.%0AFind%20examples%20from%20recent%20high-rank%20matches%20that%20show%20when%20to%20join%20a%20teamfight%20and%20when%20to%20keep%20pushing.%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-chatgpt-3]: https://chatgpt.com/?q=How%20can%20I%20steal%20Rejuvenator%20in%20Deadlock%20when%20the%20enemy%20is%20about%20to%20finish%20Mid%20Boss%3F%0AFind%20an%20overlooked%20ability%20and%20item%20combo%20for%20the%20current%20patch.%20Walk%20me%20through%20the%20entry%2C%20steal%20and%20escape%2C%20including%20what%20could%20shut%20it%20down.%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip&disable_auto_send=1
[try-claude-3]: https://claude.ai/new?q=How%20can%20I%20steal%20Rejuvenator%20in%20Deadlock%20when%20the%20enemy%20is%20about%20to%20finish%20Mid%20Boss%3F%0AFind%20an%20overlooked%20ability%20and%20item%20combo%20for%20the%20current%20patch.%20Walk%20me%20through%20the%20entry%2C%20steal%20and%20escape%2C%20including%20what%20could%20shut%20it%20down.%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
[try-grok-3]: https://grok.com/?q=How%20can%20I%20steal%20Rejuvenator%20in%20Deadlock%20when%20the%20enemy%20is%20about%20to%20finish%20Mid%20Boss%3F%0AFind%20an%20overlooked%20ability%20and%20item%20combo%20for%20the%20current%20patch.%20Walk%20me%20through%20the%20entry%2C%20steal%20and%20escape%2C%20including%20what%20could%20shut%20it%20down.%0A%0APlease%20use%20this%20skill.%0Ahttps%3A%2F%2Fgithub.com%2FNPJigaK%2Fdeadlock-uradori%2Freleases%2Flatest%2Fdownload%2Fdeadlock-uradori.zip
