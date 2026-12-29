# What happens when output falls and materials cost more?

In this illustration, food manufacturers face a 10% drop in gross output and an 8% rise in materials cost. The other seven industries stay fixed. Compare the change in food manufacturing with the change across the whole sample.

The [sample CSV](../data/sample_industries.csv) contains fictional 2021 figures in common units. The food manufacturing row reproduces the inputs in the [scenario test](../tests/test_industry_case_study.py). The other rows are synthetic comparisons. None of these figures are official statistics.

## Reading the result

For every 100 units of output, materials account for about 61 units before the change and 73 afterward. The difference between output and materials still has to cover other costs. It does not measure profit. The example treats materials as the only intermediate input in the baseline. The scenario changes only gross output and materials cost, leaving the recorded value added and intermediate inputs fixed. The scenario columns therefore do not form a balanced set of accounts.

Run `python -m src.scripts.render_industry_case_study` from the repository root to regenerate the tables. The [two-case brief](pilots/SAMPLE_COST_EXPOSURE_BRIEF_NAICS_311.md) compares a second cost assumption.

<!-- BEGIN GENERATED SCENARIO RESULTS -->

## Calculated Target-Industry Results (NAICS 311)

Observation year: 2021. Values below are generated from the committed CSV.

| Metric | Baseline | Scenario | Delta |
| --- | ---: | ---: | ---: |
| `gross_output` | 904,100.0000 | 813,690.0000 | -90,410.0000 |
| `materials_cost` | 552,700.0000 | 596,916.0000 | +44,216.0000 |
| `value_added` | 351,400.0000 | 351,400.0000 | +0.0000 |
| `idiot_index` | 1.6358 | 1.3632 | -0.2726 |
| `resilience_score` | 0.6358 | 0.5887 | -0.0471 |
| `value_added_pct` | 38.8674 | 43.1860 | +4.3186 |
| `materials_share_pct` | 61.1326 | 73.3591 | +12.2265 |
| `materials_dependency_ratio` | 0.6113 | 0.7336 | +0.1223 |
| `shock_sensitivity_index` | 0.6113 | 0.6294 | +0.0181 |
| `health_score` | 33.5700 | 31.8900 | -1.6800 |

## Calculated Portfolio-Level Results

These totals and means describe all eight bundled sample industries.

| Metric | Baseline | Scenario | Delta |
| --- | ---: | ---: | ---: |
| `gross_output_total` | 3,564,100.0000 | 3,473,690.0000 | -90,410.0000 |
| `materials_cost_total` | 2,025,200.0000 | 2,069,416.0000 | +44,216.0000 |
| `value_added_total` | 1,538,900.0000 | 1,538,900.0000 | +0.0000 |
| `idiot_index_avg` | 2.1221 | 2.0880 | -0.0341 |
| `resilience_score_avg` | 1.1221 | 1.1162 | -0.0059 |
| `health_score_avg` | 41.8100 | 41.6000 | -0.2100 |

<!-- END GENERATED SCENARIO RESULTS -->
