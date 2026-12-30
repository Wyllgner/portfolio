---
title: "TokenAudit: o contrato cumpre a oferta?"
summary: Compara o documento de oferta de um token com o contrato. Regras fixas dão o veredito; um modelo pequeno, decidindo sozinho, errou 3 de 45.
card: "A IA lê o que o token promete. Regras fixas conferem se o contrato cumpre."
scene: tokenaudit
date: 2026-08-10
area: IA e Web3
lane: research
code: https://github.com/Wyllgner/TokenAudita
paper: amorim2026tokenaudit
cover: vereditos-pt.png
cover_alt: Três promessas do documento de oferta comparadas com o mesmo contrato, com os vereditos conforme, divergente e não verificável
---

Quem compra um token que representa um ativo real, como um título ou uma cota, lê o documento de oferta. Quem controla o token é o contrato na blockchain, e nada garante que os dois digam a mesma coisa. O TokenAudit compara um com o outro, regra por regra. A IA lê o documento e explica o resultado, mas **nunca decide**: o veredito vem de regras fixas.

[![Páginas do artigo do TokenAudit](artigo/ "O artigo do BrWeb3 2026, em inglês. Role para ler as cinco páginas")](https://sol.sbc.org.br/index.php/webmedia_estendido/article/view/46644/46402)

## O problema

O documento pode prometer verificação de identidade, prazo sem negociação ou veto a investidores de um país. Tokens regulados costumam seguir o padrão ERC-3643, que permite escrever essas regras no próprio contrato. Se alguém esquece de ligar uma delas, a promessa fica só no papel, e quem investe não tem como perceber.

## Como funciona

A ferramenta recebe o texto da oferta e o endereço do token:

1. **Extração, com IA.** O modelo lista as regras prometidas, dentro de nove tipos possíveis, e copia o trecho que originou cada uma.
2. **Leitura do contrato, sem IA.** O programa consulta na blockchain o registro de identidade, a pausa e os módulos ligados ao token.
3. **Veredito, sem IA.** Regras fixas comparam a promessa com o que foi lido.
4. **Explicação, com IA.** O modelo escreve o relatório em português simples.

![Três casos no mesmo contrato. Não vender a investidores dos EUA: há módulo de restrição por país, conforme. 12 meses sem negociar as cotas: nenhum módulo de bloqueio, divergente. No máximo 50 investidores: o padrão não prevê essa regra, não verificável](vereditos-pt.png "Três casos de teste no mesmo contrato, um de cada veredito")

O terceiro veredito é proposital. Quando o contrato não permite saber, a ferramenta diz que não sabe, porque um "conforme" falso é o erro que mais prejudica quem investe.

## A IA não muda o veredito

Pedir ao modelo para não mexer no resultado não basta. Depois que ele escreve a explicação, o código grava o veredito das regras por cima do que ele tiver respondido:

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

## O resultado

Montamos 15 casos de teste sobre quatro contratos que publicamos na Sepolia, uma rede de testes. Para saber se separar as funções vale a pena, deixamos a IA dar o veredito sozinha, com as mesmas informações:

| Quem decide | gpt-5-nano | gpt-5.4-mini | Regras fixas |
|---|---|---|---|
| Vereditos certos | 42 de 45 | 45 de 45 | 15 de 15 |
| "Conforme" falso | 1 | 0 | 0 |
| Divergência que virou "não verificável" | 2 | 0 | 0 |

Os modelos responderam três vezes a cada veredito; as regras dão sempre a mesma resposta. O acerto total delas é esperado, porque o gabarito sai do mesmo contrato que elas leem. O que a tabela mostra é o risco do outro caminho: o modelo menor errou pouco, mas errou do lado perigoso, escondendo o problema. O maior acertou tudo neste conjunto, mas nada garante que isso se repita.

## Onde a IA erra

Na extração, cada documento passou cinco vezes por modelo. Quatro dos 15 eram armadilhas, sem nenhuma regra a extrair. Um deles só dizia que a empresa tem sede no Brasil, e os modelos quase sempre liam ali uma restrição de país.

| Extração | qwen2.5:3b, local | gpt-5-nano | gpt-5.4-mini |
|---|---|---|---|
| Regras prometidas que encontrou | 65,3% | 100% | 100% |
| Regras extraídas que existiam | 55,2% | 71,0% | 75,2% |
| Armadilhas em que inventou regra | 20 de 20 | 17 de 20 | 11 de 20 |

Uma regra inventada também recebe veredito. Refiz essa conta com os dados do repositório: ela gerou ao menos uma divergência falsa em 17 das 75 execuções do `gpt-5-nano` e em 11 das 75 do `gpt-5.4-mini`. A extração guarda o trecho que originou cada regra, o que permite conferir, mas o relatório ainda não mostra esse trecho.

## O artigo

*TokenAudit: Deterministic Verification of Disclosure-to-Enforcement Consistency in ERC-3643 Tokens with LLM-Based Extraction* saiu no BrWeb3, o Workshop Brasileiro de Sistemas Web3, no WebMedia 2026, páginas 418 a 422. Escrevi com Jáder Louis de S. Gonçalves (USP) e Lucas Marques da Cunha (UNIR).

[Ler o PDF no site da SBC](https://sol.sbc.org.br/index.php/webmedia_estendido/article/view/46644/46402) ou [abrir pelo DOI](https://doi.org/10.5753/webmedia_estendido.2026.33839).

## Limites

- São 15 casos, com textos e contratos que nós mesmos criamos. Não achamos uma base pública de tokens reais com seus documentos de oferta.
- A ferramenta confere se o mecanismo existe, e não se os valores batem. Um limite de 10% no documento e de 50% no contrato sairia como conforme.
- Os módulos são reconhecidos pelo nome. Um módulo próprio, fora do catálogo do padrão, pode virar uma divergência falsa.
- Com os modelos da OpenAI, o documento vai para a API deles. O modelo local evita isso, mas deixa passar um terço das regras.
