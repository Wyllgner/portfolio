---
title: "ProgSinais: feedback de programação em Libras"
summary: Explica em Libras o erro no código do estudante surdo. O índice de texto sinalizável sobe de 0,25 para 0,83, numa base pequena de desenvolvimento.
card: "A IA explica o erro no código do estudante surdo, e um avatar traduz para Libras."
scene: progsinais
date: 2026-09-30
area: IA e acessibilidade
lane: research
code: https://github.com/Wyllgner/LLMSinais
paper: amorim2026progsinais
cover: interface.png
cover_alt: Tela do ProgSinais no exercício de contagem regressiva, com o enunciado, o editor de código, o diagnóstico de laço infinito e o avatar do VLibras
---

O ProgSinais é um ambiente web de exercícios de Programação I em Python para estudantes surdos. O estudante escreve o código no navegador e recebe a explicação do erro em português simplificado, que o avatar do VLibras traduz para **Libras**. Cada dica que o modelo de linguagem escreve é medida antes de aparecer na tela: se não dá para sinalizar, ela volta para ser reescrita.

[![Páginas do artigo do ProgSinais](artigo/ "O artigo do WFA 2026. Role para ler as quatro páginas")](https://sol.sbc.org.br/index.php/webmedia_estendido/article/view/46592/46350)

## O problema

Na educação bilíngue de surdos, o português escrito é a segunda língua. As mensagens de erro do Python chegam em inglês técnico, e boa parte dos termos de computação não tem sinal estabelecido em Libras.

Mandar esse texto direto para um tradutor automático não resolve. Quando um termo não tem sinal, o avatar soletra letra por letra. Há um caso pior: na ferramenta, `range` recebeu o sinal de *ranger os dentes*, e `File`, o de *filar*. O estudante vê um sinal bem formado, sem relação com o conceito e sem nenhum aviso de que a tradução falhou.

## Como funciona

O modelo de linguagem não decide se o código está certo. Os casos de teste e um classificador de regras fazem isso; o modelo só escreve a explicação de um diagnóstico que já existe, o que deixa menos espaço para ele inventar.

![Caminho de uma submissão: sandbox, classificador, modelo de linguagem, portão de sinalizabilidade e avatar. O portão devolve ao modelo a dica reprovada, e os termos que o avatar soletra voltam para o léxico do portão](caminho-pt.png "O caminho de uma submissão, com os dois laços do sistema")

O código do estudante roda num contêiner descartável, sem rede, com limite de memória e de tempo. Um laço infinito volta como diagnóstico, sem travar a aplicação.

As dicas vêm em quatro níveis, quando o estudante pede:

1. onde olhar, sem dizer o motivo;
2. o conceito por trás do erro, sem citar o código dele;
3. uma estratégia para conferir o próprio código;
4. a correção daquele trecho, nunca do programa inteiro.

Outras duas checagens recusam a dica que entrega a solução antes da hora e a que fala de uma estrutura que não está no código.

## O portão de sinalizabilidade

Pedir ao modelo um texto fácil de sinalizar não garante que ele venha assim, então a ferramenta verifica. São três regras, e cada uma saiu de uma falha que observei: frase com mais de doze palavras, símbolo sem sinal e termo que o avatar soletraria.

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

O índice de sinalizabilidade é a fração de frases sem violação. A dica reprovada volta ao modelo com os termos problemáticos nomeados no pedido. Se a segunda versão também reprovar, fica a de melhor índice, porque uma dica imperfeita ainda ensina.

O léxico começa com 46 termos de Programação I. O que o avatar soletrar durante o uso entra na lista e passa a ser barrado nas próximas dicas.

## Do texto ao sinal

O texto na tela e o texto que vai para o avatar podem ser diferentes. O estudante lê o termo técnico, que vai precisar digitar, e o avatar recebe uma paráfrase em palavras comuns.

Enquanto o avatar sinaliza, o realce acompanha o sinal em curso, e não o parágrafo. Se um sinal não tem palavra correspondente, nada é realçado: prefiro a falta de destaque a um destaque errado.

## O que foi medido

A medição roda dentro do uso normal da ferramenta. Estes são os valores do artigo:

| Medida | Valor |
|---|---|
| Sinalizabilidade da mensagem do interpretador | 0,25 |
| Sinalizabilidade do erro simplificado | 0,83 |
| Sinais soletrados pelo avatar | 4 de 24 |
| Dicas que o portão mandou refazer | 3 de 4 |
| Dicas entregues ainda reprovadas, com índice 0,5 | 2 de 4 |
| Tokens por dica | 1.607 |
| Custo por mil dicas | US$ 0,36 |

A base é pequena e vem do desenvolvimento: três tentativas na simplificação do erro, 17 dicas, quatro delas com veredito do portão, e quatro traduções no avatar. Os números descrevem a ferramenta e não medem aprendizagem. O contraste entre 0,25 e 0,83 também não é uma comparação controlada: o índice é estimado pelo próprio verificador, e a mensagem original está em inglês.

## O artigo

*ProgSinais: uma ferramenta de feedback de programação em Libras com LLM e sinalizabilidade verificada* saiu no Workshop de Ferramentas e Aplicações (WFA) do WebMedia 2026, páginas 182 a 185, e recebeu **menção honrosa**. Escrevi com Jáder Louis de S. Gonçalves (USP) e Lucas Marques da Cunha (UNIR).

[Ler o PDF no site da SBC](https://sol.sbc.org.br/index.php/webmedia_estendido/article/view/46592/46350) ou [abrir pelo DOI](https://doi.org/10.5753/webmedia_estendido.2026.34807).

## Limites

- A ferramenta ainda não foi avaliada com estudantes surdos. É a limitação principal, e nenhum número acima a compensa.
- Nenhum sinalizante participou do projeto, do léxico, das paráfrases ou da calibração do índice.
- O índice avalia o texto antes da tradução. Ele não diz se o sinal produzido foi compreendido.
- A acurácia do classificador de erros não foi medida contra rotulagem humana, e toda a cadeia depende dele.
- As checagens contra entregar a solução reconhecem formulações já vistas; uma redação nova pode escapar.
- O enunciado, o código e o erro vão para a API da OpenAI, então o uso fica restrito a dados não sensíveis.
