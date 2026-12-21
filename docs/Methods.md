# RevenueIQ methods and audit trail

## Architecture

```mermaid
flowchart TD
    A["Hillstrom CSV"] --> B["Validate source and assign row IDs"]
    B --> C["Full-sample randomized comparisons"]
    B --> D["Stratified splits and clustering"]
    D --> E["Purchase and uplift training"]
    E --> F["Held-out policy evaluation"]
    D --> G["PostgreSQL star schema"]
    G --> H["dbt reporting tables"]
    C --> I["Dashboard and API"]
    F --> I
    D --> J["Power BI and Excel summaries"]
```

## Data dictionary

| Field | Definition |
|---|---|
| customer_id | One-based source row position. Stable only for the pinned file. |
| recency | Months since most recent prior purchase, 1 through 12. |
| history | Spending in the prior year, USD. |
| history_segment | Source band for historical spending. Retained for SQL analysis. |
| mens, womens | Binary indicators of prior purchases from each merchandise category. |
| area | Source zip_code classification. The source spelling Surburban becomes Suburban. |
| newbie | Source flag for a new customer. |
| channel | Prior order channel, one of Web, Phone or Multichannel. |
| arm | Original segment field mapped to Men, Women or Control. |
| visit, conversion | Binary website visit and purchase within 14 days. |
| spend | Total post-assignment customer spend during the 14 days, including zeros. |
| split | Training, validation or held-out test membership. |
| cohort | K-means segmentation from baseline recency and log historical spend. |
| propensity | Calibrated purchase probability for the model selected on validation data. |
| lift_Men, lift_Women | Estimated change in purchase probability against no email. |
| value_Men, value_Women | Estimated incremental spending in USD against no email. |

The published data has no persistent user IDs, order count, event timestamps, campaign cost, profit margin or opt-out records. Equal profiles may represent different customers. Removing the 6,562 repeated source rows would change treatment counts and bias the response rates. The pipeline preserves them. Average spend per buyer is available. Average order value cannot be identified without an order count.

## Statistical design

- Estimate intention-to-treat differences by assigned campaign. Keeping all randomized customers avoids conditioning on the post-treatment visit.
- The overall three-arm Pearson chi-squared test gives 55.26 on two degrees of freedom. Pairwise conversion comparisons use two-sided pooled z-tests and step-down Holm adjustment over all three contrasts.
- Pointwise 95% percentile bootstrap intervals use 3,000 within-arm resamples per outcome. To avoid allocating a large matrix of repeated rows, sample multinomial counts over each outcome's distinct observed values. This preserves zeros and gives the same empirical bootstrap distribution for the mean.
- Revenue intervals are exploratory. The adjustment covers the conversion tests only. Use the historical sample to generate hypotheses for current campaigns.
- The planning table uses an equal-sized, two-sample proportion test, observed control rate, 80% power and two-sided Bonferroni alpha 0.05/3. The metric is an absolute probability difference. A profit-powered study needs a separate variance estimate.

## Segmentation and purchase models

The fixed seed is 217. Assignment-stratified random splitting reserves 16,000 rows for test. Of the remaining 48,000, use 38,400 for fitting and 9,600 for validation. The split stratifies by campaign only. All customer inputs precede treatment. Treatment, sales, visit, conversion, customer ID and row order are excluded from propensity features.

Clustering standardizes recency and log1p(history) on training data. K-means, Ward hierarchical clustering and Gaussian mixtures are compared for two through six groups on 2,500 training records. Four K-means groups preserve a readable recency and spending distinction. The four-centroid fit used all training rows. The PCA file contains a two-dimensional rotation of the same scaled features. Stability refits use five bootstrap samples and adjusted Rand agreement. Lapsed means relatively longer recency within this dataset, not confirmed churn.

The purchase task compares logistic regression, a decision tree, random forest, XGBoost, LightGBM and CatBoost. A 12-trial Optuna search tunes XGBoost by three-fold stratified training average precision. Use validation raw average precision to select a model. Each model has sigmoid calibration fitted to validation log-odds. A fixed validation 90th percentile threshold gives precision, recall, F1 and the confusion counts. Ties can expand the positive group. Lift at 10% instead takes the top decile of test scores.

CatBoost won validation. Its test average precision was 1.385%, with 0.963% test prevalence, and ROC-AUC was 0.602. Logistic regression achieved higher test average precision. Changing the selected model after seeing the test metrics would invalidate that holdout for selection. SHAP covers a sample of 1,000 test observations for the XGBoost benchmark before calibration. The API loads that portable tree model and calibration coefficients. The planner consumes precomputed causal estimates for the fixed test population.

## Uplift and economics

For each email versus control, use all non-test records from those two arms. Only pre-treatment features enter the learners.

| Learner | Implementation |
|---|---|
| S | One logistic model with treatment and treatment-by-feature terms |
| T | Two independent logistic regressions and a difference of predictions |
| X | Impute individual differences using opposite-arm regressions and average two random forest regressions at equal propensity |
| Honest forest | Split each tree's training sample in half. Learn partitions using transformed outcomes and estimate leaf contrasts on the other half |
| Uplift forest | Same transformed-outcome partitioning with estimation on the split subsample, used as a non-honest comparator |

These two forests are transparent custom treatment-effect estimators. They do not implement every feature of a generalized random forest library. The planner fixes the honest forest design in advance and fits separate spending and conversion forests. Negative estimates are possible. Treat them as noisy group estimates. No individual counterfactual is observable.

For the top fraction q in a two-arm comparison, compute cumulative gain as the sum of 2 × (2T − 1) × purchase among selected customers divided by the full pairwise test count. T is one for the email. AUUC is the trapezoid integral. The unnormalized Qini area subtracts the straight-line reference area. Uplift at 20% is gain at 0.2 divided by 0.2. These definitions have different scales from normalized vendor metrics.

For each eligible customer, choose the permissible email with the highest estimated spending increment, provided margin × incremental spending exceeds contact cost and the lift threshold is satisfied. Equal contact costs make descending positive-profit selection optimal under a single contact limit and budget. Each row gets at most one action. With zero cost, only the contact limit and positive expected profit rule apply. ROI is undefined at zero cost.

The held-out three-arm estimate of incremental revenue per eligible customer is the sample mean of 3 × observed spend × (indicator that the observed assignment matches the rule − indicator that the observed assignment was control). The factor three follows the original randomization. A no-contact decision contributes zero. Subtract the planned contact cost after applying gross margin. The paired comparison subtracts the two policies on the same row, then uses mean ± 1.96 standard errors. This approximate interval treats the learned policies as fixed and does not account for model selection, training uncertainty or repeated exploration. The test has only 154 purchases. Rankings may change substantially in a new sample.

## Warehouse

The customer key joins one assignment and one outcome. Channel and customer segment dimensions join through dim_customer. dim_campaign joins through fact_campaign_assignment. The refresh procedure updates all six dimension and fact tables inside a transaction. The raw table, materialized arm summary, indexed buyer subset, joined view and dbt models are defined in sql/ and warehouse/. Query 35 is an execution plan and its timings depend on the machine.
