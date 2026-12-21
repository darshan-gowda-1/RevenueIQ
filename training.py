"""Fit clusters on pre-treatment attributes and compare calibrated propensity models."""

import os
import numpy as np
import pandas as pd
from sklearn import metrics as mt
from sklearn.cluster import KMeans, AgglomerativeClustering
from sklearn.mixture import GaussianMixture
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.calibration import calibration_curve
from pipeline import OUT, SEED, rollup


def segment(d, X):
    # Focus tiers on recency and prior value, independent of randomized arm.
    f = X[["recency", "history"]]
    z = StandardScaler().fit(f[d.split == "train"]).transform(f)
    sample = z[d.split == "train"][:2500]
    results = []
    for k in range(2, 7):
        for method, model in [
            ("KMeans", KMeans(k, n_init=10, random_state=SEED)),
            ("Ward", AgglomerativeClustering(k)),
            ("GMM", GaussianMixture(k, random_state=SEED)),
        ]:
            labels = model.fit_predict(sample)
            results.append(
                dict(
                    k=k,
                    method=method,
                    silhouette=mt.silhouette_score(sample, labels),
                    davies_bouldin=mt.davies_bouldin_score(sample, labels),
                    inertia=getattr(model, "inertia_", None),
                )
            )
    km = KMeans(4, n_init=15, random_state=SEED).fit(z[d.split == "train"])
    labels = km.predict(z)
    np.bincount(labels)
    # Stable names derive from ordered training centroids.
    order = sorted(range(4), key=lambda j: km.cluster_centers_[j, 0])
    names = {}
    for pair, prefix in [(order[:2], "Recent"), (order[2:], "Lapsed")]:
        lower, higher = sorted(pair, key=lambda j: km.cluster_centers_[j, 1])
        names[lower] = prefix + " / light"
        names[higher] = prefix + " / high"
    d["cohort"] = [names[l] for l in labels]
    fits = z[d.split == "train"]
    stability = [
        mt.adjusted_rand_score(
            km.predict(sample),
            KMeans(4, n_init=5, random_state=i)
            .fit(fits[np.random.default_rng(i).choice(len(fits), len(fits))])
            .predict(sample),
        )
        for i in range(5)
    ]
    pd.DataFrame(results).to_csv(OUT / "clustering.csv", index=False)
    pd.Series(stability, name="adjusted_rand").to_csv(
        OUT / "stability.csv", index=False
    )
    pcs = PCA(2).fit(fits).transform(sample)
    pd.DataFrame(
        dict(
            pc1=pcs[:, 0],
            pc2=pcs[:, 1],
            cohort=d[d.split == "train"].cohort.values[: len(sample)],
        )
    ).to_csv(OUT / "pca.csv", index=False)
    rollup(d, ["cohort", "arm"]).to_csv(OUT / "cohorts.csv", index=False)


def predict(d, X):
    import optuna, shap
    from xgboost import XGBClassifier
    from catboost import CatBoostClassifier
    from lightgbm import LGBMClassifier
    import mlflow

    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "sqlite:///runs.db"))
    mlflow.set_experiment("RevenueIQ")
    tr, va, te = [(d.split == s).values for s in ("train", "validation", "test")]
    y = d.conversion.values
    folds = StratifiedKFold(3, shuffle=True, random_state=SEED)

    def xgb(**params):
        return XGBClassifier(n_estimators=70, random_state=SEED, n_jobs=3, **params)

    def objective(t):
        model = xgb(
            max_depth=t.suggest_int("max_depth", 2, 5),
            learning_rate=t.suggest_float("learning_rate", 0.015, 0.15, log=True),
            min_child_weight=t.suggest_int("min_child_weight", 3, 24),
        )
        return cross_val_score(
            model, X[tr], y[tr], cv=folds, scoring="average_precision"
        ).mean()

    study = optuna.create_study(
        direction="maximize", sampler=optuna.samplers.TPESampler(seed=SEED)
    )
    study.optimize(objective, n_trials=12)
    study.trials_dataframe(attrs=("number", "params", "value")).to_csv(
        OUT / "tuning.csv", index=False
    )
    models = {
        "Logistic": make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)),
        "Tree": DecisionTreeClassifier(
            max_depth=4, min_samples_leaf=500, random_state=SEED
        ),
        "Forest": RandomForestClassifier(
            n_estimators=120, min_samples_leaf=150, n_jobs=3, random_state=SEED
        ),
        "XGBoost": xgb(**study.best_params),
        "LightGBM": LGBMClassifier(
            n_estimators=60,
            num_leaves=7,
            learning_rate=0.04,
            min_child_samples=300,
            verbosity=-1,
            n_jobs=3,
            random_state=SEED,
        ),
        "CatBoost": CatBoostClassifier(
            iterations=100,
            depth=4,
            learning_rate=0.07,
            verbose=False,
            thread_count=3,
            random_seed=SEED,
            allow_writing_files=False,
        ),
    }
    records = []
    pred = {}
    curves = []
    for name, model in models.items():
        model.fit(X[tr], y[tr])
        # Fit a sigmoid on validation log-odds. Rank-based selection uses validation AP.
        raw = model.predict_proba(X)[:, 1].clip(1e-7, 1 - 1e-7)
        logits = np.log(raw / (1 - raw))[:, None]
        cal = LogisticRegression().fit(logits[va], y[va])
        p = cal.predict_proba(logits)[:, 1]
        pred[name] = p
        threshold = np.quantile(p[va], 0.9)
        a, b = y[te], p[te]
        positive = b >= threshold
        tn, fp, fn, tp = mt.confusion_matrix(a, positive).ravel()
        top = np.argsort(-b)[: len(a) // 10]
        metrics = dict(
            validation_ap=mt.average_precision_score(y[va], raw[va]),
            ap=mt.average_precision_score(a, b),
            roc_auc=mt.roc_auc_score(a, b),
            log_loss=mt.log_loss(a, b),
            brier=mt.brier_score_loss(a, b),
            precision=mt.precision_score(a, positive, zero_division=0),
            recall=mt.recall_score(a, positive),
            f1=mt.f1_score(a, positive),
            tn=int(tn),
            fp=int(fp),
            fn=int(fn),
            tp=int(tp),
            lift10=a[top].mean() / a.mean(),
            threshold=threshold,
            prevalence=a.mean(),
        )
        records.append(dict(model=name, **metrics))
        obs, forecast = calibration_curve(a, b, n_bins=10, strategy="quantile")
        for i, (o, f) in enumerate(zip(obs, forecast)):
            curves.append(dict(model=name, bin=i + 1, observed=o, forecast=f))
        with mlflow.start_run(run_name=name):
            mlflow.log_params(
                {"seed": SEED, "train_rows": int(tr.sum()), "model": name}
            )
            mlflow.log_metrics(metrics)
        if name == "XGBoost":
            data = X[te].sample(1000, random_state=SEED)
            v = shap.TreeExplainer(model).shap_values(data)
            pd.DataFrame(
                {"feature": X.columns, "mean_abs_log_odds": np.abs(v).mean(axis=0)}
            ).sort_values("mean_abs_log_odds", ascending=False).to_csv(
                OUT / "shap.csv", index=False
            )
            model.get_booster().save_model(OUT / "xgboost.json")
            pd.Series(
                {
                    "intercept": cal.intercept_[0],
                    "slope": cal.coef_[0, 0],
                    "features": list(X.columns),
                }
            ).to_json(OUT / "calibration.json", indent=2)
    table = pd.DataFrame(records).sort_values("validation_ap", ascending=False)
    table.to_csv(OUT / "models.csv", index=False)
    pd.DataFrame(curves).to_csv(OUT / "reliability.csv", index=False)
    return pred[table.iloc[0].model]
