---
title: "When2Escalate: when a small model asks for help"
summary: Measures which signal should make a small model hand a task to a larger one. Checking the call's format beat the model's own confidence in 7 of 8 cases.
card: "When should a small AI model ask a larger one for help? I tested 11 signals over 2,400 runs."
scene: when2escalate
date: 2026-07-10
area: AI agents
lane: research
cover: auc-en.png
cover_alt: AUC of eleven escalation signals; schema violation reaches 0.645, ahead of every model-uncertainty signal, which sit between 0.516 and 0.579
---

An agent can run on a small model, on your own computer, and send only the hard steps to a larger model that is paid per call. Everything hinges on knowing **when** to send them. I compared eleven signals over 2,400 runs: the best one was checking whether the tool call follows the expected format, which costs no extra generation. The model's confidence in each word came out close to chance.

## The problem

Running almost everything on a small model and escalating only what it cannot handle is becoming common, usually with the promise that 80% to 90% of the steps stay local. That number is a rule of thumb, and it depends on where you set the threshold.

Studies on when to hand off to a larger model measure the uncertainty of the answer to a single question, on large servers. An agent that calls tools has another source of clues, which those studies do not compare: what happens when the call is executed.

## How it works

The agent follows the ReAct pattern, with three roles played by the same small model, served by Ollama: one plans the next step, another writes the tool call in JSON and the third checks the result. At every step, eleven signals are recorded, from two families:

- **Model uncertainty:** mean log-prob, perplexity, minimum token probability and the margin between the two most likely tokens, read at no cost; the model's own stated confidence and self-consistency across three answers, which need extra generations.
- **Execution:** failure to parse the JSON, schema violation, tool error, retry or loop, and abstention. They come from the execution itself, at no cost.

Schema violation is a simple check, with no call to the model:

```python agents/parsing.py
def validate_schema(call: ToolCall, registry: dict[str, Tool] | None = None) -> list[str]:
    """Lista de violações de schema; vazia = válido."""
    reg = registry or DEFAULT_TOOLS
    v: list[str] = []
    if call.tool not in reg:
        return [f"ferramenta inexistente: {call.tool!r}"]
    spec = reg[call.tool].parameters
    for name, p in spec.items():
        if p.required and name not in call.args:
            v.append(f"argumento obrigatório ausente: {name!r}")
    for name, value in call.args.items():
        if name not in spec:
            v.append(f"argumento inesperado: {name!r}")
            continue
        check = _TYPE_CHECKS.get(spec[name].type)
        if check and not check(value):
            v.append(f"tipo errado em {name!r}: esperado {spec[name].type}")
    return v
```

To know whether a signal is right, each task gets a label: escalating **is worth it** when the small model fails and the larger one succeeds. If not even the larger model solves it, sending the task does not help. A run stores the signals and both outcomes, and the decision to escalate is only simulated later, in the analysis. That way any threshold can be tested without running the models again.

I ran four small models (`qwen2.5:1.5b`, `qwen2.5:3b`, `llama3.2:3b` and `smollm2:1.7b`) on 300 tasks from each of two public datasets, When2Call and BFCL. Everything fit on a 4 GB GTX 1650. The larger model was `gpt-5-nano`, called through the API, with its answers cached. The API cost US$0.26 in total.

## The result

![Eleven signals ranked by AUC. Schema violation 0.645; self-consistency 0.579; stated confidence 0.559; token margin 0.544; retry or loop 0.523; abstention 0.521; minimum token probability 0.518; mean log-prob and perplexity 0.516; tool error and parse failure 0.503](auc-en.png "AUC of each signal against the label; the bar is the 95% interval. 0.5 is chance")

AUC says how often the signal gives a higher score to a task that should go up than to one that should not. In 634 of the 2,400 runs escalating was worth it. Schema violation reached 0.645, and the best uncertainty signal, self-consistency, 0.579. Across the eight model and dataset pairs, execution won in seven.

The signals read from each token's probability sat around 0.52. The model can be sure of every word and still call the wrong tool.

To see the effect on the agent, I simulated escalating the tasks where the schema was violated, about half of them. I compared it with three other policies: everything on the small model, half of the tasks drawn at random, and everything on the larger model.

| Tasks | Local only | Random | Larger only | Schema |
|---|---|---|---|---|
| Solved | 57.1% | 70.3% | 83.5% | **74.6%** |
| Sent to the larger | 0% | 50% | 100% | **≈ 50%** |

For the same number of calls, the trigger solves 4.3 points more than chance. It is a real gain, but a modest one: an AUC of 0.645 shows that no signal is a good predictor on its own. What the measurement supports is the comparison between the families.

## Measuring per cell

The scale of the log-prob changes from one model to another. If you pool the runs of all four models, a signal looks better just because it separates the models, not the tasks. That is why each AUC is computed within each model and dataset pair, and then averaged.

The difference is large. Token margin scores 0.601 pooled and 0.544 per cell. A classifier that combines all eleven signals reaches 0.705 pooled, but per cell it drops to 0.632, below schema violation alone.

## Limits

- The tools are simulated from each task's schema. That is why tool errors and retries barely show up, and those signals stay close to chance. With real APIs, which fail and time out, they would fire more often.
- I ran a single seed. Self-consistency, the best uncertainty signal, depends on sampling, so its value in each cell is a single draw.
- The Wilcoxon test over the eight cells gives p = 0.0156, but eight is few. Counting only the wins, seven out of eight, it would be about 0.07.
- The label comes from a single answer by `gpt-5-nano`, chosen for its cost. A stronger model would solve more tasks and change some of the labels.
- In When2Call it is enough to get the tool name right, which makes the small model's success rate optimistic. In BFCL the arguments must match too.
- These are two datasets and four small models. Larger models and other kinds of tools remain open.
