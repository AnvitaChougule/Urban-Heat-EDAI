import json
import logging
from pathlib import Path
from typing import Dict, Any, List
from catboost import CatBoostRegressor

logger = logging.getLogger(__name__)

class ModelLoader:
    _instance = None
    _model: CatBoostRegressor = None
    _summary: Dict[str, Any] = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def load(self, model_path: Path, summary_path: Path):
        if self._model is not None and self._summary is not None:
            return self._model, self._summary

        if not model_path.exists():
            raise FileNotFoundError(f"Model file not found at: {model_path}")
        if not summary_path.exists():
            raise FileNotFoundError(f"Summary JSON not found at: {summary_path}")

        logger.info(f"Loading model summary from {summary_path}")
        with open(summary_path, "r", encoding="utf-8") as f:
            self._summary = json.load(f)

        logger.info(f"Loading CatBoost model from {model_path}")
        self._model = CatBoostRegressor()
        self._model.load_model(str(model_path))

        # Validate feature alignment
        model_features = list(self._model.feature_names_ or [])
        summary_features = self._summary.get("feature_cols", [])

        if model_features and model_features != summary_features:
            raise ValueError(
                f"Model feature mismatch! Model has {len(model_features)} features, summary has {len(summary_features)}"
            )

        logger.info(
            f"Successfully loaded CatBoost model ({getattr(self._model, 'tree_count_', 'N/A')} trees, {len(model_features)} features)"
        )
        return self._model, self._summary

    @property
    def model(self) -> CatBoostRegressor:
        if self._model is None:
            raise RuntimeError("Model has not been loaded. Call load() first.")
        return self._model

    @property
    def summary(self) -> Dict[str, Any]:
        if self._summary is None:
            raise RuntimeError("Summary has not been loaded. Call load() first.")
        return self._summary

    @property
    def feature_cols(self) -> List[str]:
        return self.summary.get("feature_cols", [])

    @property
    def cat_cols(self) -> List[str]:
        return self.summary.get("cat_cols", ["season", "region_id", "lcz"])

    @property
    def phys_params(self) -> Dict[str, float]:
        return self.summary.get("phys_params", {})
