---
title: "ProgSinais: programming feedback in Libras"
summary: Explains a Deaf student's coding error in Brazilian Sign Language. The signable-text index rises from 0.25 to 0.83, on a small development base.
card: "AI explains a Deaf student's coding error, and an avatar signs it in Libras."
scene: progsinais
date: 2026-09-30
area: AI and accessibility
lane: research
code: https://github.com/Wyllgner/LLMSinais
paper: amorim2026progsinais
cover: interface.png
cover_alt: ProgSinais screen on the countdown exercise, with the lesson, the code editor, the infinite loop diagnosis and the VLibras avatar
---

ProgSinais is a web environment for introductory Python exercises, built for Deaf students. The student writes code in the browser and gets the error explained in simplified Portuguese, which the VLibras avatar translates into **Libras** (Brazilian Sign Language). Every hint the language model writes is measured before it reaches the screen: if it can't be signed, it goes back to be rewritten.

[![Pages of the ProgSinais paper](artigo/ "The WFA 2026 paper, in Portuguese. Scroll to read its four pages")](https://sol.sbc.org.br/index.php/webmedia_estendido/article/view/46592/46350)

## The problem

In bilingual Deaf education in Brazil, written Portuguese is the second language. Python's error messages arrive in technical English, and most computing terms have no established sign in Libras.

Sending that text straight to an automatic translator doesn't solve it. When a term has no sign, the avatar spells it letter by letter. There is a worse case: in the tool, `range` got the sign for *ranger*, to grind one's teeth, and `File` the sign for *filar*, to scrounge. The student sees a well-formed sign that has nothing to do with the concept, with no warning that the translation failed.

## How it works

The language model doesn't decide whether the code is right. Test cases and a rule-based classifier do that; the model only writes the explanation of a diagnosis that already exists, which leaves it less room to make things up.

![The path of a submission: sandbox, classifier, language model, signability gate and avatar. The gate sends a rejected hint back to the model, and the terms the avatar spells go back to the gate's lexicon](caminho-en.png "The path of a submission, with the system's two loops")

The student's code runs in a disposable container with no network and with memory and time limits. An infinite loop comes back as a diagnosis, without freezing the application.

Hints come in four levels, when the student asks:

1. where to look, without saying why;
2. the concept behind the error, without quoting their code;
3. one strategy to check their own code;
4. the fix for that snippet, never for the whole program.

Two other checks reject a hint that gives the solution away too early and one that mentions a structure the code doesn't have.

## The signability gate

Asking the model for text that is easy to sign doesn't guarantee it, so the tool checks. There are three rules, each one drawn from a failure I observed: a sentence over twelve words, a symbol with no sign, and a term the avatar would spell out.

```php SinalizabilidadeService.php
<?php

private function violacoesDaFrase(string $frase): array
{
    $violacoes = [];

    $palavras = preg_split('/\s+/u', trim($frase), -1, PREG_SPLIT_NO_EMPTY) ?: [];

    if (count($palavras) > self::PALAVRAS_POR_FRASE) {
        $violacoes[] = ['regra' => 'frase_longa', 'trecho' => $frase];
    }

    foreach (self::SIMBOLOS as $simbolo) {
        if (str_contains($frase, $simbolo)) {
            $violacoes[] = ['regra' => 'simbolo_sem_sinal', 'trecho' => $frase];
            break;
        }
    }

    foreach ($palavras as $palavra) {
        if ($this->lexico->contem($palavra)) {
            $violacoes[] = ['regra' => 'termo_sem_sinal', 'trecho' => $frase, 'termo' => $palavra];
        }
    }

    return $violacoes;
}
```

The signability index is the share of sentences with no violation. A rejected hint goes back to the model with the problem terms named in the request. If the second version is rejected too, the one with the better index stays, because an imperfect hint still teaches.

The lexicon starts with 46 introductory programming terms. Whatever the avatar spells out during use joins the list and is blocked in the next hints.

## From text to sign

The text on the screen and the text sent to the avatar can differ. The student reads the technical term, which they will have to type, and the avatar gets a paraphrase in everyday words.

While the avatar signs, the highlight follows the current sign, not the paragraph. If a sign has no matching word, nothing is highlighted: I prefer no highlight to a wrong one.

## What was measured

The measurement runs inside the tool's normal use. These are the values in the paper:

| Measure | Value |
|---|---|
| Signability of the interpreter message | 0.25 |
| Signability of the simplified error | 0.83 |
| Signs spelled out by the avatar | 4 of 24 |
| Hints the gate sent back | 3 of 4 |
| Hints delivered still rejected, with index 0.5 | 2 of 4 |
| Tokens per hint | 1,607 |
| Cost per thousand hints | US$ 0.36 |

The base is small and comes from development: three attempts at simplifying the error, 17 hints, four of them with a verdict from the gate, and four avatar translations. The numbers describe the tool and do not measure learning. Nor is 0.25 against 0.83 a controlled comparison: the verifier itself estimates the index, and the original message is in English.

## The paper

*ProgSinais: uma ferramenta de feedback de programação em Libras com LLM e sinalizabilidade verificada* (in Portuguese) appeared in the Workshop on Tools and Applications (WFA) at WebMedia 2026, pages 182 to 185, and received an **honorable mention**. I wrote it with Jáder Louis de S. Gonçalves (USP) and Lucas Marques da Cunha (UNIR).

[Read the PDF on the SBC website](https://sol.sbc.org.br/index.php/webmedia_estendido/article/view/46592/46350) or [open it by DOI](https://doi.org/10.5753/webmedia_estendido.2026.34807).

## Limits

- The tool has not been evaluated with Deaf students yet. This is the main limitation, and no number above makes up for it.
- No signer took part in the design, the lexicon, the paraphrases or the calibration of the index.
- The index evaluates the text before translation. It doesn't say whether the resulting sign was understood.
- The error classifier's accuracy has not been measured against human labels, and the whole chain depends on it.
- The checks against giving the solution away recognize wordings already seen; a new one may slip through.
- The problem statement, the code and the error go to the OpenAI API, so use is restricted to non-sensitive data.
