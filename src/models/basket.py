"""Market basket analysis — Apriori association rules with MLflow tracking."""

import logging

import mlflow
import pandas as pd

from src.config.settings import settings

log = logging.getLogger(__name__)


def run_basket_analysis(transactions: list[list[str]], min_support: float = 0.01, min_confidence: float = 0.3, min_lift: float = 1.2) -> pd.DataFrame:
    """
    Run Apriori + association rules on a list of transaction baskets.
    Logs to MLflow. Returns rules DataFrame.
    """
    from mlxtend.frequent_patterns import apriori, association_rules
    from mlxtend.preprocessing import TransactionEncoder

    mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
    mlflow.set_experiment("basket_analysis")

    te = TransactionEncoder()
    te_array = te.fit(transactions).transform(transactions)
    basket_df = pd.DataFrame(te_array, columns=te.columns_)

    with mlflow.start_run(run_name="apriori"):
        mlflow.log_param("min_support", min_support)
        mlflow.log_param("min_confidence", min_confidence)
        mlflow.log_param("min_lift", min_lift)
        mlflow.log_param("n_transactions", len(transactions))

        frequent = apriori(basket_df, min_support=min_support, use_colnames=True)
        rules = association_rules(frequent, metric="lift", min_threshold=min_lift)
        rules = rules[rules["confidence"] >= min_confidence].copy()
        rules = rules.sort_values("lift", ascending=False)

        mlflow.log_metric("n_frequent_itemsets", len(frequent))
        mlflow.log_metric("n_rules", len(rules))

        # Save rules CSV as artifact
        rules_path = "/tmp/basket_rules.csv"
        rules.to_csv(rules_path, index=False)
        mlflow.log_artifact(rules_path)

        log.info(f"Basket analysis: {len(frequent)} itemsets, {len(rules)} rules")

    return rules
