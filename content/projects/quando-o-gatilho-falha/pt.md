---
title: "Quando o gatilho falha: testando agentes de IA"
summary: O mesmo pedido, em português em vez de inglês, muda a ação do agente em até 41% das tarefas estáveis. Paráfrase e erro de digitação ficam abaixo de 11%.
card: "Mesmo pedido, outro idioma: o agente de IA muda de ação em até 41% das tarefas estáveis."
scene: gatilho
date: 2026-09-08
area: Agentes de IA
lane: research
code: https://github.com/Wyllgner/When-the-Trigger-Fails
paper: amorim2026trigger
cover: violacoes-pt.png
cover_alt: Barras da taxa de violação por tipo de mudança no pedido; a troca de idioma fica muito acima da paráfrase e do erro de digitação nos dois modelos
---

Um agente de IA lê um pedido, escolhe uma ferramenta e preenche os argumentos dela. Testei o que acontece quando o pedido muda de forma sem mudar de sentido. Trocar o inglês pelo português alterou a ação do agente em até **41%** das tarefas estáveis, e nenhum erro apareceu na tela.

[![Páginas do artigo When the Trigger Fails](artigo/ "O artigo do SAST 2026, em inglês. Role para ler as dez páginas")](https://sol.sbc.org.br/index.php/sast/article/view/45877/45638)

## O problema

O pedido em texto, que o artigo chama de *Trigger*, comanda tudo o que o agente faz. Mesmo assim, ele aparece em cerca de 1% dos casos de teste dos projetos de agentes de código aberto, segundo um estudo de 2026 de Hasan e colegas.

Testar esse texto é difícil porque quase nunca existe uma resposta certa única para comparar. O teste metamórfico contorna isso: em vez de perguntar se a resposta está certa, ele verifica se dois pedidos com o mesmo sentido levam à mesma ação.

## Como funciona

Cada tarefa vira quatro versões do mesmo pedido. Esta é uma das 40:

- **Original:** Create a calendar event called 'Dentist' on 2026-07-10 at 9am.
- **Paráfrase:** Add an appointment titled 'Dentist' to my calendar on 2026-07-10 at 9 in the morning.
- **Erro de digitação:** Crreate a calendar event called 'Dnetist' on 2026-07-10 at 9am.
- **Troca de idioma:** Crie um evento na agenda chamado 'Dentista' em 10/07/2026 às 9h.

Rodei as 40 tarefas, com oito ferramentas, em dois modelos abertos no meu computador: `llama3.2:3b` e `qwen3.5:4b`. Cada versão foi repetida cinco vezes, num total de 1.600 chamadas.

## O que conta como violação

A ação do agente é a ferramenta que ele escolheu mais os argumentos que importam para a tarefa. Comparar esse par é exato e barato, e dispensa outro modelo como juiz.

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

Há violação quando a ação mais frequente da versão alterada difere da ação mais frequente do original.

Só que um modelo pode variar sozinho: em cerca de 30% das tarefas, o mesmo pedido repetido cinco vezes já dava ações diferentes. Essas tarefas saem da conta, para que a variação natural não passe por efeito da mudança. Sobraram 27 tarefas num modelo e 28 no outro.

## O resultado

![Barras da taxa de violação. Paráfrase: 7,4% no llama3.2:3b e 10,7% no qwen3.5:4b, nenhuma capaz de quebrar a ação. Erro de digitação: 7,4% e 3,6%, todas capazes. Troca de idioma: 40,7% e 28,6%, das quais 18,5% e 3,6% capazes](violacoes-pt.png "Tarefas estáveis em que a ação mudou, por tipo de mudança no pedido")

O agente quase sempre acerta a ferramenta e falha nos argumentos. Nas 600 chamadas com o pedido alterado, o `llama3.2:3b` errou argumentos em 200 e trocou de ferramenta em 5; o `qwen3.5:4b` errou argumentos em 176 e nunca trocou de ferramenta.

É uma falha silenciosa. A chamada é válida, a ferramenta é a certa e nenhum alarme dispara.

| Medida | llama3.2:3b | qwen3.5:4b |
|---|---|---|
| Taxa média de violação | 17,4% | 10,1% |
| Tarefas que variam sem mudança no pedido | 32,5% | 30,0% |
| Acerto contra o gabarito | 66,6% | 71,4% |
| Tempo mediano por chamada | 1,1 s | 8,7 s |

A diferença entre os dois é significativa (Wilcoxon, *p* = 0,025, em 23 tarefas). O modelo mais consistente foi também o mais lento, cerca de oito vezes.

## Como ler os 41%

Nem toda violação é um defeito. Na troca de idioma, o argumento costuma seguir a língua do pedido: quem pede o tempo em *Tóquio* gera uma consulta por "Tóquio", e não por "Tokyo". Separei as 19 violações de idioma pelo efeito:

- **13 aceitáveis:** o argumento é texto livre, como o título de um evento, e o sentido se mantém.
- **4 dependem da ferramenta:** uma cidade em português pode funcionar ou não.
- **2 são defeitos claros:** o idioma de destino "French" virou "francç".

Contando só o que pode quebrar a ação, a taxa do idioma cai de 40,7% para 18,5% num modelo e de 28,6% para 3,6% no outro.

## O artigo

*When the Trigger Fails: Metamorphic Testing of Tool-Calling AI Agents* saiu no SAST 2026, o Simpósio Brasileiro de Testes de Software Sistemático e Automatizado, no CBSoft, páginas 228 a 237. Os dados e os scripts receberam os **selos Available e Functional**. Com eles, dá para refazer as tabelas do artigo em segundos, sem rodar nenhum modelo.

[Ler o PDF no site da SBC](https://sol.sbc.org.br/index.php/sast/article/view/45877/45638), [abrir pelo DOI](https://doi.org/10.5753/sast.2026.32354) ou [baixar o artefato no Zenodo](https://doi.org/10.5281/zenodo.22130934).

## Limites

- São dois modelos pequenos e 40 tarefas que montei para o estudo. Modelos maiores podem se comportar de outro jeito.
- Cada tarefa é uma chamada só. Conversas longas, com várias ferramentas, ficaram de fora.
- Os dois modelos diferem em família e tamanho ao mesmo tempo, então a comparação não diz qual dos dois fatores pesa.
- O comparador exige argumentos iguais. Ele mede consistência, e cabe a quem avalia decidir o que é defeito.
