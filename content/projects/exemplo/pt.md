---
title: Previsão de demanda (exemplo)
summary: Projeto de exemplo com dados sintéticos. O modelo erra 18% menos que o método clássico, mês a mês.
date: 2025-06-01
area: Previsão
lane: research
code: https://github.com/exemplo/previsao-de-demanda
cover: erro-por-mes.png
cover_alt: Barras do erro médio por mês; o modelo fica abaixo do método clássico em todos os meses
---

Este é um projeto de exemplo, com dados sintéticos, só para mostrar como fica um estudo de caso. O modelo erra **18% menos** que o método clássico em todos os meses do teste.

![Barras do erro médio por mês; o modelo fica abaixo do método clássico em todos os meses](erro-por-mes.png "Erro médio mensal (WAPE), dados sintéticos")

```python figura
res = backtest(dados, modelos=["ets", "lgbm_quantil"], origens=12)
res.wape_mensal().grafico_pares(base="ets")
```

## O problema

Uma loja compra estoque semanas antes de vender. Prever demais é dinheiro parado; prever de menos é prateleira vazia. O método clássico acompanha a média e erra justamente nas semanas de promoção.

## O método

Em vez de um número só, o modelo prevê três: um cenário baixo, o mais provável e um alto.

```python modelo.py
import lightgbm as lgb

# Três modelos: cenário baixo, mais provável e alto
modelos = {
    q: lgb.LGBMRegressor(objective="quantile", alpha=q, n_estimators=600) for q in (0.1, 0.5, 0.9)
}
for q, modelo in modelos.items():
    modelo.fit(X_treino, y_treino)
```

A faixa verde é o intervalo de 80%: nas promoções ela se abre, e as vendas reais ficam dentro dela.

![Vendas semanais com a linha do modelo, a faixa do intervalo e a linha tracejada do método clássico](intervalo.png "A mesma série, com o intervalo do modelo")

```python figura
p10, p50, p90 = (modelos[q].predict(X_teste) for q in (0.1, 0.5, 0.9))
grafico_intervalo(y_teste, p50, faixa=(p10, p90), comparar=ets)
```

## Validação

Treino com o passado e prevejo o mês seguinte, doze vezes. Todas as métricas aparecem, inclusive a que o modelo perde.

| Métrica | Método clássico | Meu modelo |
|---|---|---|
| Erro médio (WAPE) | 15,6% | 12,8% |
| Erro nas semanas de promoção | 31,2% | 19,7% |
| Tempo de treino | 40 s | 4 min |

## Limites

- Lojas novas, sem histórico: nos primeiros meses o erro volta ao do método clássico.
- Eventos que nunca aconteceram nos dados: o intervalo não sabe que deveria se abrir.
