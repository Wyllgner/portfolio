---
title: "DMathDetect: sinais de discalculia com IA"
summary: Protótipo que busca sinais de discalculia em 25 questões de matemática. Acertou 84 de 100 casos de teste, todos sintéticos.
card: "Protótipo de IA que busca sinais de discalculia no acerto e no tempo de 25 questões."
scene: dmathdetect
date: 2025-02-15
area: IA na educação
lane: research
code: https://github.com/Wyllgner/DMathDetect
cover: areas-pt.png
cover_alt: Acerto médio em cada uma das cinco áreas do questionário, menor nos casos com sinais de discalculia
---

Discalculia é um transtorno que dificulta aprender matemática, e os sinais costumam passar por falta de estudo. O DMathDetect é um protótipo para apoiar a triagem no ensino básico: a criança responde a um questionário, e um modelo de IA olha **os acertos e o tempo** para indicar se vale procurar uma avaliação. Ele não dá diagnóstico.

## O problema

Quem percebe primeiro a dificuldade costuma ser quem dá aula, e nem sempre há um profissional por perto para avaliar. A ideia foi dar a educadores e psicopedagogos um primeiro filtro, simples de aplicar e fácil de entender.

## Como funciona

1. **Cadastro.** O profissional cria uma conta e registra a criança.
2. **Questionário.** São 25 questões, cinco de cada área: senso numérico, cálculo simples, compreensão de tempo e espaço, reconhecimento de padrões e memória de trabalho. As áreas vêm dos critérios do DSM-5 e da literatura sobre discalculia.
3. **Modelo.** O sistema calcula o acerto e o tempo médio em cada área. Esses dez números entram numa árvore de decisão.
4. **Relatório.** A tela mostra gráficos por área e por questão, que podem ser salvos em PDF.

O site foi feito em React, com Node.js e MySQL no cadastro e Flask para servir o modelo.

## Os dados

Não tínhamos respostas de crianças reais. Usamos uma base sintética de 500 casos, criada a partir de estudos sobre discalculia, com 195 marcados com sinais.

![Acerto médio por área, com sinais e sem sinais de discalculia. Senso numérico: 42% e 56%. Cálculo simples: 40% e 59%. Tempo e espaço: 36% e 62%. Reconhecimento de padrões: 36% e 59%. Memória de trabalho: 38% e 59%](areas-pt.png "Acerto médio por área na base sintética de 500 casos")

## O modelo

Escolhemos uma árvore de decisão porque dá para ler o caminho até a resposta, pergunta por pergunta. Numa triagem, quem recebe o resultado precisa poder questioná-lo. O tamanho da árvore foi escolhido por validação cruzada:

```python ia.py
param_grid = {
    "max_depth": [3, 4, 5, 6, 7, 8],
    "min_samples_split": [2, 5, 10],
    "min_samples_leaf": [1, 2, 5],
}
grid_search = GridSearchCV(
    DecisionTreeClassifier(random_state=42),
    param_grid,
    cv=5,
    scoring="accuracy",
)
grid_search.fit(X_train, y_train)
```

## O resultado

Treinamos com 400 casos e testamos nos outros 100:

| Medida | Valor |
|---|---|
| Acertos no teste | 84 de 100 |
| Casos com sinais que o modelo encontrou | 34 de 39 |
| Alarmes falsos | 11 de 61 |
| Acerto médio na validação cruzada | 86,4% |

Esses números mostram que o modelo aprendeu o padrão da base sintética. Eles **não dizem** como ele se sairia com crianças reais.

## Quem fez

Fiz o projeto com Andrey Riça e Lucas Marques da Cunha.

## Limites

- Nenhuma criança respondeu ao questionário neste estudo. Falta validar com dados reais e com profissionais da área.
- Os rótulos da base sintética seguem um padrão simples, o que deixa a tarefa mais fácil do que seria na prática.
- É um protótipo e não está pronto para uso. A tela e o modelo ainda usam escalas diferentes para os acertos, o que precisa ser corrigido.
- Um uso real exigiria proteger melhor os dados das crianças e dos responsáveis.
