# Can you jump from the same wall twice?

**Fictional exercise.** The training option, reports, clip, numbers and test URLs below are invented. This example illustrates how to change an answer when the conditions change. It makes no claim about the live game.

## What the player wants

> I saw someone jump twice from the same wall. Can I count on it to escape?

## Follow the evidence

| What turns up | What changes |
|---|---|
| An English report records a second jump with a training option enabled and a wall-normal velocity of −5 units/s. | A single success establishes a reported case. The setting may matter. Preserve the minus sign. |
| A Japanese account repeats the same test. | The second URL helps locate the original. It adds no independent attempt. |
| An independent test records a failure with the option disabled and mentions Clip X. | An unconditional recommendation is too strong. Look for the missing conditions. |
| All twelve search hits in a two-route check are already familiar. | Clip X is still unresolved. Repetition of text alone is insufficient to close the search. |
| A separate text account describes Clip X as another failed attempt. | The test can now account for the reference. The actual video and inputs remain unobserved. |

## An answer the player can use

> Keep a second escape route available. In these reports, the repeat jump worked in training with a special option enabled and failed with it disabled. The translation describes the same successful attempt.
>
> **What remains open** — The written account of Clip X adds a reported failure. The footage is unavailable, so it cannot tell us whether the contact angle was the same.
>
> **Hypothesis** — The setting might reset eligibility for another jump. A different wall angle could also explain the result. To distinguish them, compare attempts using the same wall plane, approach speed and inputs while varying only the setting. A successful repeat with the setting off would weaken the reset explanation.

## Run it offline

From the repository root, use Python 3.11 or later.

```sh
python -B -m unittest discover -s tests -p test_research.py -v
```

[The test](../../tests/test_research.py) creates the documents in a temporary directory, blocks network and external commands, and checks the evidence records. It also tests a fabricated quotation, a dropped minus sign and an attempt to claim a prediction using a result already on file. The text above is an example of human interpretation. The test neither generates an answer nor scores a model.
