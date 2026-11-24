import logging
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
import pandas as pd
from catboost import CatBoostRegressor, Pool
from app.config import settings

logger = logging.getLogger(__name__)

class ShapExplainer:
    @classmethod
    def compute_shap_values(
        cls,
        model: CatBoostRegressor,
        X: pd.DataFrame,
        feature_cols: List[str],
        cat_cols: List[str],
        batch_size: int = 5000,
        sample_size: Optional[int] = None
    ) -> Tuple[np.ndarray, np.ndarray, float, float]:
        """
        Computes native TreeSHAP values matching Cell 11 of notebook:
          - Batches of batch_size
          - pool = Pool(X_batch, cat_features=cat_idx)
          - ShapValues matrix of shape (N, num_features + 1)
          - Base value is the last column
          - Verifies additivity: base + sum(SHAP) == residual
        """
        if sample_size and sample_size < len(X):
            logger.info(f"Subsampling {sample_size} records for SHAP calculation")
            indices = np.random.RandomState(42).choice(len(X), sample_size, replace=False)
            X_eval = X.iloc[indices].copy().reset_index(drop=True)
        else:
            X_eval = X.copy().reset_index(drop=True)

        cat_idx = [feature_cols.index(c) for c in cat_cols if c in feature_cols]
        num_features = len(feature_cols)
        n_samples = len(X_eval)

        sv_all = np.empty((n_samples, num_features), dtype=np.float32)
        base_vals = np.empty(n_samples, dtype=np.float32)

        logger.info(f"Running CatBoost TreeSHAP on {n_samples} points in batches of {batch_size}")
        for st in range(0, n_samples, batch_size):
            en = min(st + batch_size, n_samples)
            batch = X_eval.iloc[st:en]
            pool = Pool(batch, cat_features=cat_idx)
            sv = np.asarray(model.get_feature_importance(pool, type="ShapValues"), dtype=np.float32)

            if sv.shape != (en - st, num_features + 1):
                raise ValueError(f"Unexpected SHAP output shape: {sv.shape}, expected: {(en-st, num_features+1)}")

            sv_all[st:en] = sv[:, :-1]
            base_vals[st:en] = sv[:, -1]

        # Additivity verification against model prediction
        model_pred = model.predict(X_eval).astype(np.float32)
        err = base_vals + sv_all.sum(axis=1) - model_pred
        additivity_mae = float(np.mean(np.abs(err)))
        additivity_max = float(np.max(np.abs(err)))

        logger.info(f"TreeSHAP completed. Additivity MAE: {additivity_mae:.6f}, Max: {additivity_max:.6f}")
        return sv_all, base_vals, additivity_mae, additivity_max

    @classmethod
    def summarize_global_shap(
        cls,
        sv_all: np.ndarray,
        feature_cols: List[str]
    ) -> List[Dict[str, Any]]:
        """
        Computes global feature importance rankings from SHAP values:
          mean absolute SHAP, mean signed SHAP, median absolute SHAP.
        """
        rows = []
        for j, feat in enumerate(feature_cols):
            v = sv_all[:, j].astype(float)
            rows.append({
                "feature": feat,
                "mean_abs_shap": round(float(np.mean(np.abs(v))), 5),
                "mean_signed_shap": round(float(np.mean(v)), 5),
                "median_abs_shap": round(float(np.median(np.abs(v))), 5),
                "max_abs_shap": round(float(np.max(np.abs(v))), 5),
                "std_shap": round(float(np.std(v)), 5)
            })

        rows.sort(key=lambda x: x["mean_abs_shap"], reverse=True)
        for rank, r in enumerate(rows, start=1):
            r["rank"] = rank
        return rows

    @classmethod
    def explain_local_point(
        cls,
        model: CatBoostRegressor,
        X_row: pd.DataFrame,
        feature_cols: List[str],
        cat_cols: List[str],
        physics_lst: float,
        final_lst: float
    ) -> Dict[str, Any]:
        """
        Computes local waterfall breakdown for a single prediction point.
        """
        cat_idx = [feature_cols.index(c) for c in cat_cols if c in feature_cols]
        pool = Pool(X_row, cat_features=cat_idx)
        sv = np.asarray(model.get_feature_importance(pool, type="ShapValues"), dtype=np.float32)[0]

        feature_shaps = sv[:-1]
        base_val = float(sv[-1])
        predicted_residual = float(base_val + np.sum(feature_shaps))

        contributions = []
        for feat, val, shap_val in zip(feature_cols, X_row.iloc[0], feature_shaps):
            contributions.append({
                "feature": feat,
                "value": str(val),
                "shap_value": round(float(shap_val), 4),
                "direction": "heating" if shap_val > 0 else "cooling"
            })

        contributions.sort(key=lambda x: abs(x["shap_value"]), reverse=True)

        top_positive = [c for c in contributions if c["shap_value"] > 0][:8]
        top_negative = [c for c in contributions if c["shap_value"] < 0][:8]

        return {
            "physics_lst_C": round(physics_lst, 3),
            "base_residual_C": round(base_val, 4),
            "predicted_residual_C": round(predicted_residual, 4),
            "final_predicted_lst_C": round(final_lst, 3),
            "top_heating_drivers": top_positive,
            "top_cooling_buffers": top_negative,
            "all_contributions": contributions
        }
