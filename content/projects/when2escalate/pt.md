---
title: "When2Escalate: quando o modelo pequeno pede ajuda"
summary: Mede que sinal deve fazer um modelo pequeno passar a tarefa a um maior. Conferir o formato da chamada venceu a confiança do próprio modelo em 7 de 8 casos.
card: "Quando uma IA pequena deve pedir ajuda a uma maior? Testei 11 sinais em 2.400 execuções."
scene: when2escalate
date: 2026-07-10
area: Agentes de IA
lane: research
cover: auc-pt.png
cover_alt: AUC de onze sinais de escalonamento; a violação de schema fica em 0,645, à frente de todos os sinais de incerteza do modelo, que ficam entre 0,516 e 0,579
---

Um agente pode rodar num modelo pequeno, no próprio computador, e mandar só os passos difíceis para um modelo maior, pago por chamada. Tudo depende de saber **quando** mandar. Comparei onze sinais em 2.400 execuções: o melhor foi conferir se a chamada de ferramenta segue o formato esperado, que não custa nenhuma geração a mais. A confiança que o modelo tem em cada palavra ficou perto do acaso.

## O problema

A ideia de rodar quase tudo num modelo pequeno e escalonar só o que ele não dá conta é cada vez mais comum, e costuma vir com a promessa de que 80% a 90% dos passos ficam no computador. Esse número é uma regra de bolso, e depende de onde se põe o limite.

Os estudos sobre quando passar a vez a um modelo maior medem a incerteza da resposta a uma pergunta isolada, em servidores grandes. Num agente que chama ferramentas existe outra fonte de pistas, que esses estudos não comparam: o que acontece quando a chamada é executada.

## Como funciona

O agente segue o padrão ReAct, com três papéis feitos pelo mesmo modelo pequeno, servido pelo Ollama: um planeja o próximo passo, outro escreve a chamada de ferramenta em JSON e o terceiro confere o resultado. A cada passo, onze sinais são registrados, de duas famílias:

- **Incerteza do modelo:** log-prob médio, perplexidade, probabilidade mínima de token e margem entre os dois tokens mais prováveis, lidos sem custo; confiança declarada pelo próprio modelo e autoconsistência entre três respostas, que exigem gerações a mais.
- **Execução:** falha ao ler o JSON, violação de schema, erro da ferramenta, repetição ou laço, e abstenção. Saem da própria execução, sem custo.

A violação de schema é uma checagem simples, sem nenhuma chamada ao modelo:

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

Para saber se um sinal acerta, cada tarefa recebe um rótulo: escalonar **vale a pena** quando o modelo pequeno erra e o maior acerta. Se nem o maior resolve, mandar a tarefa não adianta. A execução guarda os sinais e os dois desfechos, e a decisão de escalonar só é simulada depois, na análise. Assim dá para testar qualquer limite sem rodar os modelos de novo.

Rodei quatro modelos pequenos (`qwen2.5:1.5b`, `qwen2.5:3b`, `llama3.2:3b` e `smollm2:1.7b`) em 300 tarefas de cada uma de duas bases públicas, When2Call e BFCL. Tudo coube numa GTX 1650 de 4 GB. O modelo maior foi o `gpt-5-nano`, chamado por API, com as respostas guardadas em cache. A API custou US$ 0,26 no total.

## O resultado

![Onze sinais ordenados pela AUC. Violação de schema 0,645; autoconsistência 0,579; confiança declarada 0,559; margem entre tokens 0,544; repetição ou laço 0,523; abstenção 0,521; probabilidade mínima de token 0,518; log-prob médio e perplexidade 0,516; erro de ferramenta e falha de parsing 0,503](auc-pt.png "AUC de cada sinal contra o rótulo; o traço é o intervalo de 95%. 0,5 é o acaso")

A AUC diz com que frequência o sinal dá nota maior a uma tarefa que deveria subir do que a uma que não deveria. Em 634 das 2.400 execuções escalonar valia a pena. A violação de schema chegou a 0,645, e o melhor sinal de incerteza, a autoconsistência, a 0,579. Nas oito combinações de modelo e base, a execução venceu em sete.

Os sinais lidos das probabilidades de cada token ficaram em torno de 0,52. O modelo pode estar seguro de cada palavra e ainda assim chamar a ferramenta errada.

Para ver o efeito no agente, simulei escalonar as tarefas em que o schema foi violado, cerca de metade delas. Comparei com três outras políticas: tudo no modelo pequeno, metade das tarefas sorteadas e tudo no modelo maior.

| Tarefas | Só local | Ao acaso | Só o maior | Schema |
|---|---|---|---|---|
| Resolvidas | 57,1% | 70,3% | 83,5% | **74,6%** |
| Enviadas ao maior | 0% | 50% | 100% | **≈ 50%** |

Pelo mesmo número de chamadas, o gatilho resolve 4,3 pontos a mais que o acaso. É um ganho real, mas modesto: a AUC de 0,645 mostra que nenhum dos sinais é um bom preditor sozinho. O que a medida sustenta é a comparação entre as famílias.

## Medir por célula

A escala do log-prob muda de um modelo para outro. Juntando as execuções dos quatro modelos, um sinal parece melhor só porque separa os modelos, e não as tarefas. Por isso cada AUC é calculada dentro de cada par de modelo e base, e depois tirada a média.

A diferença é grande. A margem entre tokens marca 0,601 com tudo junto e 0,544 por célula. Um classificador que combina os onze sinais chega a 0,705 com tudo junto, mas, por célula, fica em 0,632, abaixo da violação de schema sozinha.

## Limites

- As ferramentas são simuladas a partir do schema de cada tarefa. Por isso erro de ferramenta e repetição quase não aparecem, e esses sinais ficam perto do acaso. Com APIs reais, que falham e demoram, eles disparariam mais.
- Rodei uma única semente. A autoconsistência, o melhor sinal de incerteza, depende de sorteio, então seu valor em cada célula é uma amostra só.
- O teste de Wilcoxon sobre as oito células dá p = 0,0156, mas oito é pouco. Contando só as vitórias, sete em oito, daria cerca de 0,07.
- O rótulo vem de uma única resposta do `gpt-5-nano`, escolhido pelo custo. Um modelo mais forte resolveria mais tarefas e mudaria parte dos rótulos.
- No When2Call basta acertar o nome da ferramenta, o que deixa o acerto do modelo pequeno otimista. No BFCL os argumentos também precisam bater.
- São duas bases e quatro modelos pequenos. Modelos maiores e outros tipos de ferramenta ficam em aberto.
