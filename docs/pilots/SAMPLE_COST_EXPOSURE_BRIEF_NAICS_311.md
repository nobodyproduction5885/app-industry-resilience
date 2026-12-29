# Food manufacturing · Materials cost exposure

The [2021 illustrative eight-industry dataset](../../data/sample_industries.csv) gives food manufacturing 904,100 units of output and 552,700 units of materials cost. In this example materials consume about 61.13% of gross output. The figures are fictional and share the same unit of measure.

## Which assumption puts more pressure on the business?

| Assumptions | Gross output | Materials cost | Output per unit of materials cost | Materials share |
| --- | ---: | ---: | ---: | ---: |
| Output down 10%, materials up 8% | 813,690.0000 | 596,916.0000 | 1.3632 | 73.3591% |
| Output down 5%, materials up 15% | 858,895.0000 | 635,605.0000 | 1.3513 | 74.0026% |

The second case leaves more output in absolute terms, yet materials take a larger share of it. For a purchasing review, check whether quoted increases apply to every input and which contracts let the business adjust selling prices.

Divide materials cost by output to reproduce the share. Divide output by materials cost to reproduce the adjacent ratio. The [scenario test](../../tests/test_commercial_pilot_brief.py) checks both cases before rounding.

These scenarios are sensitivity checks, not accounting-balanced or causal forecasts. They leave volumes, input substitution and other costs outside the model. See the [full worked example](../INDUSTRY_SHOCK_CASE_STUDY.md) for the first case.
