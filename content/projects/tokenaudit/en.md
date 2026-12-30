---
title: "TokenAudit: does the token keep its promises?"
summary: Compares a token's offering document with its contract. Fixed rules give the verdict; a small model deciding alone got 3 of 45 wrong.
card: "AI reads what a token promises. Fixed rules check whether the contract delivers."
scene: tokenaudit
date: 2026-08-10
area: AI and Web3
lane: research
code: https://github.com/Wyllgner/TokenAudita
paper: amorim2026tokenaudit
cover: vereditos-en.png
cover_alt: Three promises from the offering document compared with the same contract, with the verdicts compliant, divergent and not verifiable
---

People who buy a token that stands for a real asset, such as a bond or a fund share, read the offering document. What controls the token is the contract on the blockchain, and nothing guarantees that the two say the same thing. TokenAudit compares them, rule by rule. The AI reads the document and explains the result, but it **never decides**: the verdict comes from fixed rules.

[![Pages of the TokenAudit paper](artigo/ "The BrWeb3 2026 paper. Scroll to read its five pages")](https://sol.sbc.org.br/index.php/webmedia_estendido/article/view/46644/46402)

## The problem

The document may promise identity checks, a period with no trading or a ban on investors from a country. Regulated tokens often follow the ERC-3643 standard, which lets these rules be written into the contract itself. If someone forgets to switch one on, the promise exists only on paper, and investors have no way to notice.

## How it works

The tool takes the offering text and the token address:

1. **Extraction, with AI.** The model lists the promised rules, within nine possible types, and copies the passage behind each one.
2. **Reading the contract, no AI.** The program queries the blockchain for the identity registry, the pause state and the modules linked to the token.
3. **Verdict, no AI.** Fixed rules compare the promise with what was read.
4. **Explanation, with AI.** The model writes the report in plain Portuguese.

![Three cases on the same contract. No sales to US investors: there is a country restriction module, compliant. 12 months with no trading: no lock-up module, divergent. At most 50 investors: the standard has no such rule, not verifiable](vereditos-en.png "Three test cases on the same contract, one for each verdict")

The third verdict is deliberate. When the contract gives no way to know, the tool says it doesn't know, because a false "compliant" is the error that hurts investors most.

## The AI can't change the verdict

Asking the model to leave the result alone is not enough. After it writes the explanation, the code writes the verdict from the rules over whatever the model answered:

```python explainer.py
def _enforce_verdicts(report: dict, results: list[Result]) -> dict:
    by_type = {r.rule_type.value: r for r in results}
    for item in report.get("itens", []):
        r = by_type.get(item.get("rule_type"))
        if r is not None:
            item["semaforo"] = _SEMAFORO[r.verdict]
            item["verdict"] = r.verdict.value
    return report
```

## The result

We built 15 test cases over four contracts that we deployed on Sepolia, a test network. To find out whether splitting the roles pays off, we let the AI give the verdict alone, with the same information:

| Who decides | gpt-5-nano | gpt-5.4-mini | Fixed rules |
|---|---|---|---|
| Correct verdicts | 42 of 45 | 45 of 45 | 15 of 15 |
| False "compliant" | 1 | 0 | 0 |
| Divergence turned into "not verifiable" | 2 | 0 | 0 |

The models answered each verdict three times; the rules always give the same answer. Their perfect score is expected, because the answer key comes from the same contract they read. What the table shows is the risk of the other path: the smaller model made few mistakes, but on the dangerous side, hiding the problem. The larger one got everything right on this set, but nothing guarantees it would do so again.

## Where the AI gets it wrong

For extraction, each document went through each model five times. Four of the 15 were traps, with no rule to extract. One of them only said that the company is based in Brazil, and the models almost always read a country restriction there.

| Extraction | qwen2.5:3b, local | gpt-5-nano | gpt-5.4-mini |
|---|---|---|---|
| Promised rules it found | 65.3% | 100% | 100% |
| Extracted rules that were real | 55.2% | 71.0% | 75.2% |
| Traps where it invented a rule | 20 of 20 | 17 of 20 | 11 of 20 |

An invented rule also gets a verdict. I redid this count with the data in the repository: it led to at least one false divergence in 17 of the 75 runs of `gpt-5-nano` and in 11 of the 75 of `gpt-5.4-mini`. The extraction keeps the passage behind each rule, which makes it possible to check, but the report doesn't show that passage yet.

## The paper

*TokenAudit: Deterministic Verification of Disclosure-to-Enforcement Consistency in ERC-3643 Tokens with LLM-Based Extraction* appeared at BrWeb3, the Brazilian Workshop on Web3 Systems, at WebMedia 2026, pages 418 to 422. I wrote it with Jáder Louis de S. Gonçalves (USP) and Lucas Marques da Cunha (UNIR).

[Read the PDF on the SBC website](https://sol.sbc.org.br/index.php/webmedia_estendido/article/view/46644/46402) or [open it by DOI](https://doi.org/10.5753/webmedia_estendido.2026.33839).

## Limits

- There are 15 cases, with texts and contracts we made ourselves. We found no public set of real tokens with their offering documents.
- The tool checks that the mechanism exists, not that the values match. A 10% limit in the document and 50% in the contract would come out as compliant.
- Modules are recognized by name. A custom module, outside the standard's catalog, may become a false divergence.
- With the OpenAI models, the document goes to their API. The local model avoids that, but misses a third of the rules.
