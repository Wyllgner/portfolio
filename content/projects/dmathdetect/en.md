---
title: "DMathDetect: signs of dyscalculia with AI"
summary: A prototype that looks for signs of dyscalculia in 25 math questions. It got 84 of 100 test cases right, all of them synthetic.
card: "An AI prototype that looks for signs of dyscalculia in the accuracy and timing of 25 questions."
scene: dmathdetect
date: 2025-02-15
area: AI in education
lane: research
code: https://github.com/Wyllgner/DMathDetect
cover: areas-en.png
cover_alt: Average accuracy in each of the five areas of the questionnaire, lower in the cases with signs of dyscalculia
---

Dyscalculia is a disorder that makes it hard to learn math, and its signs are often taken for a lack of study. DMathDetect is a prototype to support screening in basic education: the child answers a questionnaire, and an AI model looks at **accuracy and time** to suggest whether an assessment is worth seeking. It does not give a diagnosis.

## The problem

The first person to notice the difficulty is usually a teacher, and there isn't always a professional nearby to assess it. The idea was to give educators and educational psychologists a first filter, simple to apply and easy to understand.

## How it works

1. **Sign-up.** The professional creates an account and registers the child.
2. **Questionnaire.** There are 25 questions, five for each area: number sense, simple calculation, understanding of time and space, pattern recognition and working memory. The areas come from the DSM-5 criteria and the literature on dyscalculia.
3. **Model.** The system computes accuracy and average time in each area. Those ten numbers go into a decision tree.
4. **Report.** The screen shows charts by area and by question, which can be saved as a PDF.

The site was built in React, with Node.js and MySQL for the records and Flask to serve the model.

## The data

We had no answers from real children. We used a synthetic set of 500 cases, created from studies on dyscalculia, with 195 marked as having signs.

![Average accuracy by area, with and without signs of dyscalculia. Number sense: 42% and 56%. Simple calculation: 40% and 59%. Time and space: 36% and 62%. Pattern recognition: 36% and 59%. Working memory: 38% and 59%](areas-en.png "Average accuracy by area in the synthetic set of 500 cases")

## The model

We chose a decision tree because the path to the answer can be read, question by question. In screening, whoever gets the result must be able to challenge it. The size of the tree was chosen by cross-validation:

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

## The result

We trained on 400 cases and tested on the other 100:

| Measure | Value |
|---|---|
| Correct on the test set | 84 of 100 |
| Cases with signs that the model found | 34 of 39 |
| False alarms | 11 of 61 |
| Average accuracy in cross-validation | 86.4% |

These numbers show that the model learned the pattern in the synthetic set. They **do not say** how it would do with real children.

## Who made it

I built the project with Andrey Riça and Lucas Marques da Cunha.

## Limits

- No child answered the questionnaire in this study. It still needs validation with real data and with professionals in the field.
- The labels in the synthetic set follow a simple pattern, which makes the task easier than it would be in practice.
- It is a prototype and is not ready for use. The screen and the model still use different scales for accuracy, which needs fixing.
- Real use would require better protection for the data of children and their guardians.
