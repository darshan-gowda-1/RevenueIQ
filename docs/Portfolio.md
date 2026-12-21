# Portfolio and interview guide

## Suggested demo

1. Open the offline overview. Start with the business decision and compare the randomized groups.
2. Display the customer segments. Explain why the highest-spending customers may have bought anyway.
3. Open Experiments. Explain how a 0.681 percentage point difference can also be a 118.8% relative increase.
4. Set a $100 budget and a $0.05 per-contact cost. Show the 2,000-contact cap and the campaign allocation. Distinguish the forecast from the historical estimate.
5. Open Model lab. Explain why predicting purchase and predicting incremental response need different labels and evaluation metrics.
6. Finish with the recommendation to compare the two policies in a new randomized test.

## Resume wording

Use these bullets after running and reviewing the project. Edit them to reflect your own verified work. The project was developed with coding assistance. Credit that help when asked. The historical treatment effect belongs to the original experiment.

### Data analyst version

**RevenueIQ | SQL, PostgreSQL, dbt, Excel, Power BI, Python**

- Analyzed 64,000 randomized customer records through 35 PostgreSQL queries and a dimensional reporting model, reconciling 578 buyers and $67,258 in observed sales.
- Compared three campaign arms using conversion tests and bootstrap intervals, estimating a $0.77 increase in revenue per customer for the men's email versus no contact.
- Explored campaign cost, gross margin and targeting constraints using an interactive dashboard and a formula-driven Excel workbook.

### Data scientist version

**RevenueIQ | Python, scikit-learn, XGBoost, CatBoost, causal inference, MLflow**

- Benchmarked six purchase classifiers and five treatment-effect learners per campaign using a 16,000-customer holdout and metrics for rare outcomes.
- Evaluated personalized targeting with inverse probability weighting and paired uncertainty intervals. Found insufficient evidence that personalization outperformed a single campaign under assumed costs.

## Questions to prepare for

**Why avoid accuracy?** Predicting no purchase for all 64,000 customers yields 99.10% accuracy while identifying no buyers. Average precision, top-decile lift and calibration better describe purchase ranking and probability quality.

**Why keep identical rows?** The source is a customer-level trial without identifiers. Two people may share all reported attributes. Deleting repeated rows would alter group sizes.

**Why can optimized forecasts exceed experimental estimates?** Ranking customers by noisy estimates concentrates upward errors. Held-out outcomes provide a separate check.

**Why not just target high-propensity customers?** Some customers would buy without a message. Marketing value depends on the difference caused by sending it.

**What would improve the system?** A current randomized campaign with real costs, unsubscribe measures, consent records, repeated purchase history and a prospective policy comparison.

**Which part would you extend yourself?** Add a fresh dataset or an independent SQL question, reproduce the calculations, write a regression test and document how the recommendation changed. Keep those contributions visible in version control.
