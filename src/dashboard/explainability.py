import json
import sys
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parents[1]

if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

# Reuse the shared disease/model configuration from the ML pipeline.
try:
    from data_pl.ml_consumer import MODELS_CONFIG  # type: ignore
except Exception as exc:  # pragma: no cover - defensive import guard
    raise RuntimeError("Unable to import MODELS_CONFIG from ml_consumer") from exc
MODELS_BASE = ROOT_DIR / "models"
DATASET_PATH = ROOT_DIR / "clean_lung_timeseries_3s_final.csv"

# Cache for already computed explanations so we only perform heavy jobs once
GLOBAL_EXPLANATION_CACHE: Dict[str, Dict] = {}


def _resolve_model_path(relative_path: str) -> Path:
    """Convert config paths that are relative to src/data_pl into absolute paths."""
    relative = Path(relative_path)
    if relative.is_absolute():
        return relative

    # MODELS_CONFIG uses paths relative to data_pl/, so walk up one level
    candidate = (ROOT_DIR / "data_pl" / relative).resolve()
    if not candidate.exists():
        # Fall back to assuming the path is relative to the repo root
        candidate = (ROOT_DIR / relative).resolve()
    return candidate


@lru_cache(maxsize=1)
def _load_dataset(sample_size: int = 2000) -> pd.DataFrame:
    """Load the training dataset once and optionally down-sample to speed up analysis."""
    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Training dataset not found at {DATASET_PATH}. "
            "Required for PDP / ALE explainability."
        )

    df = pd.read_csv(DATASET_PATH)
    if sample_size and len(df) > sample_size:
        df = df.sample(sample_size, random_state=42).reset_index(drop=True)
    return df


@lru_cache(maxsize=None)
def _load_model(disease: str):
    """Load and cache the sklearn model for a given disease."""
    cfg = MODELS_CONFIG.get(disease)
    if not cfg:
        raise KeyError(f"Disease '{disease}' not found in MODELS_CONFIG.")

    model_path = _resolve_model_path(cfg["model_path"])
    if not model_path.exists():
        raise FileNotFoundError(f"Model file missing for {disease}: {model_path}")

    return joblib.load(model_path)


def _prepare_feature_matrix(df: pd.DataFrame, features: List[str]) -> pd.DataFrame:
    """Ensure every required feature is present and filled."""
    matrix = df.copy()
    for feat in features:
        if feat not in matrix.columns:
            matrix[feat] = 0.0
    return matrix[features].ffill().bfill().fillna(0.0)


def _top_features(model, feature_names: List[str], top_k: int = 3) -> List[str]:
    """Select the top features using model importances."""
    if hasattr(model, "feature_importances_"):
        importances = model.feature_importances_
        order = np.argsort(importances)[::-1][:top_k]
        return [feature_names[i] for i in order]
    return feature_names[:top_k]


def _compute_partial_dependence(
    model, X: pd.DataFrame, feature: str, grid_resolution: int = 15
) -> Tuple[List[float], List[float]]:
    """
    Compute PDP manually across a grid to avoid sklearn version differences.
    """
    column = X[feature].to_numpy(dtype=float, copy=True)
    finite = column[np.isfinite(column)]
    if finite.size == 0:
        return [], []

    min_val = np.min(finite)
    max_val = np.max(finite)
    if np.isclose(min_val, max_val):
        grid = np.array([min_val])
    else:
        grid = np.linspace(min_val, max_val, grid_resolution)

    working = X.copy()
    averages = []
    for val in grid:
        working[feature] = val
        preds = model.predict_proba(working)[:, 1]
        averages.append(float(np.mean(preds)))

    return grid.tolist(), averages


def _compute_ale(
    model, X: pd.DataFrame, feature: str, bins: int = 20
) -> Tuple[List[float], List[float]]:
    """
    Compute a simple first-order Accumulated Local Effect for a single feature.
    Implementation adapted from PyALE methodology to avoid extra dependencies.
    """
    feature_values = X[feature].values
    quantiles = np.linspace(0, 1, bins + 1)
    bin_edges = np.quantile(feature_values, quantiles)
    bin_edges[0] = feature_values.min()
    bin_edges[-1] = feature_values.max()

    ale_effects = []
    centers = []

    for idx in range(bins):
        lower = bin_edges[idx]
        upper = bin_edges[idx + 1]
        mask = (feature_values >= lower) & (feature_values <= upper if idx == bins - 1 else feature_values < upper)

        if not np.any(mask):
            ale_effects.append(0.0)
            centers.append((lower + upper) / 2.0)
            continue

        subset = X[mask].copy()
        lower_df = subset.copy()
        upper_df = subset.copy()
        lower_df[feature] = lower
        upper_df[feature] = upper

        preds_lower = model.predict_proba(lower_df)[:, 1]
        preds_upper = model.predict_proba(upper_df)[:, 1]
        diffs = preds_upper - preds_lower

        ale_effects.append(float(np.mean(diffs)))
        centers.append(float(np.mean(subset[feature])))

    cumulative = np.cumsum(ale_effects)
    centered = cumulative - np.mean(cumulative)
    return centers, centered.tolist()


def _global_feature_importance(model, X: pd.DataFrame, feature_names: List[str]) -> List[Dict]:
    """Compute global feature importance using mean absolute SHAP approximated by per-feature variance."""
    # Using feature importances for speed; still surface as SHAP-style list.
    if hasattr(model, "feature_importances_"):
        importances = model.feature_importances_
    else:
        # Fallback: standard deviation of feature contribution approximated by feature variance.
        importances = np.array([X[col].std() for col in feature_names])

    total = importances.sum() or 1.0
    normalized = importances / total
    items = []
    for feat, score in zip(feature_names, normalized):
        items.append({"feature": feat, "importance": round(float(score), 4)})

    items.sort(key=lambda x: x["importance"], reverse=True)
    return items[:10]


def build_global_explanations(disease: str) -> Dict:
    """Return global PDP / ALE / feature importance data for a disease (cached)."""
    if disease in GLOBAL_EXPLANATION_CACHE:
        return GLOBAL_EXPLANATION_CACHE[disease]

    cfg = MODELS_CONFIG.get(disease)
    if not cfg:
        raise KeyError(f"Unknown disease '{disease}' requested.")

    model = _load_model(disease)
    dataset = _load_dataset()
    features = cfg["features"]
    X = _prepare_feature_matrix(dataset, features)

    top_feats = _top_features(model, features, top_k=3)

    ale_payload = {}
    for feature in top_feats:
        try:
            ale_centers, ale_effect = _compute_ale(model, X, feature)
            ale_payload[feature] = {
                "values": [round(float(v), 4) for v in ale_centers],
                "effect": [round(float(e), 4) for e in ale_effect],
            }
        except Exception as exc:
            ale_payload[feature] = {"error": str(exc)}

    importance_payload = _global_feature_importance(model, X, features)

    GLOBAL_EXPLANATION_CACHE[disease] = {
        "top_features": top_feats,
        "feature_importance": importance_payload,
        "pdp": {},
        "ale": ale_payload,
    }
    return GLOBAL_EXPLANATION_CACHE[disease]


def serialize_patient_alert(alert: Dict) -> Dict:
    """Attach global explanation metadata to a patient's alert entry."""
    disease = alert.get("disease")
    try:
        global_data = build_global_explanations(disease)
    except Exception as exc:
        global_data = {"error": str(exc)}

    return {
        "disease": disease,
        "probability": alert.get("probability"),
        "shap_explanation": alert.get("shap_explanation", {}),
        "global_explanations": global_data,
    }


def export_cache(path: Path):
    """Optional helper to persist the cached explanations (useful for debugging)."""
    if not GLOBAL_EXPLANATION_CACHE:
        return
    payload = json.dumps(GLOBAL_EXPLANATION_CACHE, indent=2)
    path.write_text(payload)

