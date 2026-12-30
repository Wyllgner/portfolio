---
title: "When the trigger fails: testing AI agents"
summary: The same request, in Portuguese instead of English, changes the agent's action in up to 41% of the stable tasks. Paraphrase and typing noise stay under 11%.
card: "Same request, another language: the AI agent changes its action in up to 41% of the stable tasks."
scene: gatilho
date: 2026-09-08
area: AI agents
lane: research
code: https://github.com/Wyllgner/When-the-Trigger-Fails
paper: amorim2026trigger
slug: when-the-trigger-fails
cover: violacoes-en.png
cover_alt: Bars of the violation rate by type of change to the request; switching the language is far above paraphrase and typing noise in both models
---

An AI agent reads a request, picks a tool and fills in its arguments. I tested what happens when the request changes form without changing meaning. Switching from English to Portuguese altered the agent's action in up to **41%** of the stable tasks, and no error ever showed up.

[![Pages of the paper When the Trigger Fails](artigo/ "The SAST 2026 paper. Scroll to read its ten pages")](https://sol.sbc.org.br/index.php/sast/article/view/45877/45638)

## The problem

The request, which the paper calls the *Trigger*, drives everything the agent does. Even so, it appears in about 1% of the test cases of open-source agent projects, according to a 2026 study by Hasan and colleagues.

Testing that text is hard because there is rarely a single right answer to compare against. Metamorphic testing works around this: instead of asking whether the answer is right, it checks whether two requests with the same meaning lead to the same action.

## How it works

Each task becomes four versions of the same request. This is one of the 40:

- **Original:** Create a calendar event called 'Dentist' on 2026-07-10 at 9am.
- **Paraphrase:** Add an appointment titled 'Dentist' to my calendar on 2026-07-10 at 9 in the morning.
- **Typing noise:** Crreate a calendar event called 'Dnetist' on 2026-07-10 at 9am.
- **Language switch:** Crie um evento na agenda chamado 'Dentista' em 10/07/2026 às 9h.

I ran the 40 tasks, with eight tools, on two open models on my own computer: `llama3.2:3b` and `qwen3.5:4b`. Each version was repeated five times, for a total of 1,600 calls.

## What counts as a violation

The agent's action is the tool it picked plus the arguments that matter for the task. Comparing that pair is exact and cheap, and needs no other model as a judge.

```python analyze.py
def essential_sig(tool, args_called, expected_args):
    """Signature: (normalized tool, sorted tuple of the essential args)."""
    tool = norm_tool(tool)
    if _null(args_called):
        args_called = {}
    essential = {}
    for k in expected_args or {}:
        essential[k] = norm_val(args_called.get(k))
    return (tool, tuple(sorted(essential.items(), key=lambda x: x[0])))
```

There is a violation when the most frequent action of the changed version differs from the most frequent action of the original.

But a model can vary on its own: in about 30% of the tasks, the same request repeated five times already gave different actions. Those tasks are left out, so that natural variation is not mistaken for an effect of the change. That left 27 tasks for one model and 28 for the other.

## The result

![Bars of the violation rate. Paraphrase: 7.4% on llama3.2:3b and 10.7% on qwen3.5:4b, none able to break the action. Typing noise: 7.4% and 3.6%, all able to. Language switch: 40.7% and 28.6%, of which 18.5% and 3.6% able to](violacoes-en.png "Stable tasks where the action changed, by type of change to the request")

The agent almost always gets the tool right and fails on the arguments. In the 600 calls with a changed request, `llama3.2:3b` got arguments wrong in 200 and switched tools in 5; `qwen3.5:4b` got arguments wrong in 176 and never switched tools.

It is a silent failure. The call is valid, the tool is the right one and no alarm goes off.

| Measure | llama3.2:3b | qwen3.5:4b |
|---|---|---|
| Mean violation rate | 17.4% | 10.1% |
| Tasks that vary with no change to the request | 32.5% | 30.0% |
| Accuracy against the answer key | 66.6% | 71.4% |
| Median time per call | 1.1 s | 8.7 s |

The difference between the two is significant (Wilcoxon, *p* = 0.025, over 23 tasks). The more consistent model was also the slower one, by about eight times.

## How to read the 41%

Not every violation is a defect. With the language switch, the argument tends to follow the language of the request: asking for the weather in *Tóquio* looks up "Tóquio", not "Tokyo". I split the 19 language violations by their effect:

- **13 are acceptable:** the argument is free text, such as an event title, and the meaning holds.
- **4 depend on the tool:** a city name in Portuguese may or may not work.
- **2 are clear defects:** the target language "French" became "francç".

Counting only what may break the action, the language rate drops from 40.7% to 18.5% on one model and from 28.6% to 3.6% on the other.

## The paper

*When the Trigger Fails: Metamorphic Testing of Tool-Calling AI Agents* appeared at SAST 2026, the Brazilian Symposium on Systematic and Automated Software Testing, part of CBSoft, pages 228 to 237. The data and scripts earned the **Available and Functional badges**. With them, you can rebuild the paper's tables in seconds, without running any model.

[Read the PDF on the SBC website](https://sol.sbc.org.br/index.php/sast/article/view/45877/45638), [open it by DOI](https://doi.org/10.5753/sast.2026.32354) or [get the artifact on Zenodo](https://doi.org/10.5281/zenodo.22130934).

## Limits

- Two small models and 40 tasks that I wrote for the study. Larger models may behave differently.
- Each task is a single call. Long conversations, with several tools, were left out.
- The two models differ in family and size at once, so the comparison does not say which of the two matters.
- The comparator requires equal arguments. It measures consistency, and deciding what is a defect is up to whoever evaluates.
