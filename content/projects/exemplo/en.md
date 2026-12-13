---
title: Demand forecasting (sample)
summary: A sample project with synthetic data. The model's error is 18% lower than the classic method, month after month.
date: 2025-06-01
area: Forecasting
lane: research
code: https://github.com/exemplo/previsao-de-demanda
cover: erro-por-mes.png
cover_alt: Bars of the mean error per month; the model stays below the classic method every month
---

This is a sample project, with synthetic data, only to show what a case study looks like. The model's error is **18% lower** than the classic method in every month of the test.

![Bars of the mean error per month; the model stays below the classic method every month](erro-por-mes.png "Mean monthly error (WAPE), synthetic data")

```python figure
res = backtest(data, models=["ets", "lgbm_quantile"], origins=12)
res.monthly_wape().paired_chart(base="ets")
```

## The problem

A store buys stock weeks before it sells. Forecasting too much is money sitting still; too little is an empty shelf. The classic method follows the average and misses exactly the promotion weeks.

## The method

Instead of a single number, the model forecasts three: a low scenario, the most likely one and a high one.

```python model.py
import lightgbm as lgb

# Three models: low, most likely and high scenario
models = {
    q: lgb.LGBMRegressor(objective="quantile", alpha=q, n_estimators=600) for q in (0.1, 0.5, 0.9)
}
for q, model in models.items():
    model.fit(X_train, y_train)
```

The green band is the 80% interval: it widens in promotions, and actual sales stay inside it.

![Weekly sales with the model's line, the interval band and the classic method's dashed line](intervalo.png "The same series, with the model's interval")

```python figure
p10, p50, p90 = (models[q].predict(X_test) for q in (0.1, 0.5, 0.9))
interval_chart(y_test, p50, band=(p10, p90), compare=ets)
```

## Validation

Train on the past and forecast the next month, twelve times. Every metric is shown, including the one the model loses.

| Metric | Classic method | My model |
|---|---|---|
| Mean error (WAPE) | 15.6% | 12.8% |
| Error in promotion weeks | 31.2% | 19.7% |
| Training time | 40 s | 4 min |

## Limits

- New stores with no history: in the first months the error goes back to the classic method's.
- Events that never happened in the data: the interval does not know it should widen.
