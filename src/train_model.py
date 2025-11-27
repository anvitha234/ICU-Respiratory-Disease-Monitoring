# train_multidisease_models.py

import os
import numpy as np
import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import classification_report, roc_auc_score

DATA_PATH = "clean_lung_timeseries_3s_final.csv"
MODELS_DIR = "models"


# ---------------------------------------------------------
# Common feature engineering
# ---------------------------------------------------------

def prepare_common_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Prepare common derived features used by several models:
      - FIO2_frac = FiO2 (%) / 100
      - SF_ratio = SpO2 / FIO2_frac
      - MAP_combined = ART_MBP if present else NIBP_MBP
      - Gender one-hot (gender_M, gender_F) if not already present
      - Age fallback if missing
    """
    df = df.copy()

    # FiO2 fraction
    if "Solar8000/FIO2" in df.columns:
        df["FIO2_frac"] = df["Solar8000/FIO2"] / 100.0
    else:
        df["FIO2_frac"] = np.nan

    # Avoid divide-by-zero and nonsense
    df.loc[df["FIO2_frac"] <= 0, "FIO2_frac"] = np.nan

    # SpO2 / FiO2 = SF ratio
    if "Solar8000/PLETH_SPO2" in df.columns:
        df["SF_ratio"] = df["Solar8000/PLETH_SPO2"] / df["FIO2_frac"]
    else:
        df["SF_ratio"] = np.nan

    # Combined MAP from arterial or non-invasive
    art_col = "Solar8000/ART_MBP"
    nibp_col = "Solar8000/NIBP_MBP"
    df["MAP_combined"] = np.nan

    if art_col in df.columns and nibp_col in df.columns:
        df["MAP_combined"] = df[art_col].fillna(df[nibp_col])
    elif art_col in df.columns:
        df["MAP_combined"] = df[art_col]
    elif nibp_col in df.columns:
        df["MAP_combined"] = df[nibp_col]

    # Gender one-hot if needed
    if "gender_M" not in df.columns and "gender_F" not in df.columns:
        if "gender" in df.columns:
            dummies = pd.get_dummies(df["gender"], prefix="gender")
            df = pd.concat([df, dummies], axis=1)
        else:
            df["gender_M"] = 0
            df["gender_F"] = 0

    # Ensure both gender columns exist
    if "gender_M" not in df.columns:
        df["gender_M"] = 0
    if "gender_F" not in df.columns:
        df["gender_F"] = 0

    # Age fallback
    if "age" not in df.columns:
        df["age"] = 0

    return df


# ---------------------------------------------------------
# Model comparison function - trains multiple models and compares
# ---------------------------------------------------------

def train_and_compare_models(df: pd.DataFrame,
                             feature_cols: list,
                             label_col: str,
                             disease_name: str) -> list:
    """
    Train multiple models for a disease and return comparison metrics.
    
    Returns:
        List of dicts, one per model type, with metrics.
    """
    print(f"\n=== Training multiple models for: {disease_name} (label={label_col}) ===")
    
    # Drop rows without label
    df_sub = df.dropna(subset=[label_col]).copy()
    df_sub[label_col] = df_sub[label_col].astype(int)
    
    positives = int(df_sub[label_col].sum())
    total = int(len(df_sub))
    print(f"Label distribution for {label_col}: {positives} / {total} positives")
    
    if positives == 0:
        print(f"[WARN] No positive samples for {label_col}. Skipping.")
        return []
    elif positives < 30:
        print(f"[WARN] Very few positives ({positives}) for {label_col}; model may overfit.")
    
    # Features + simple imputation
    X = df_sub[feature_cols].fillna(0.0)
    y = df_sub[label_col]
    
    # Handle single-class case
    unique_classes = y.unique()
    if len(unique_classes) < 2:
        print(f"[WARN] Only one class present in {label_col}. Skipping.")
        return []
    
    # Train-test split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    
    # Scale features for models that need it (SVM, Logistic Regression, KNN)
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    # Define all models to compare
    models = {
        "Random Forest": RandomForestClassifier(
            n_estimators=200,
            max_depth=None,
            n_jobs=-1,
            random_state=42,
            class_weight="balanced"
        ),
        "SVM": SVC(
            probability=True,
            random_state=42,
            class_weight="balanced",
            kernel="rbf",
            C=1.0
        ),
        "Decision Tree": DecisionTreeClassifier(
            random_state=42,
            class_weight="balanced",
            max_depth=20
        ),
        "Logistic Regression": LogisticRegression(
            random_state=42,
            class_weight="balanced",
            max_iter=1000
        ),
        "Gradient Boosting": GradientBoostingClassifier(
            n_estimators=100,
            random_state=42,
            learning_rate=0.1,
            max_depth=5
        ),
        "K-Nearest Neighbors": KNeighborsClassifier(
            n_neighbors=5,
            weights="distance"
        ),
        "Naive Bayes": GaussianNB()
    }
    
    all_metrics = []
    
    for model_name, model in models.items():
        print(f"\n  Training {model_name}...")
        try:
            # Use scaled features for certain models
            if model_name in ["SVM", "Logistic Regression", "K-Nearest Neighbors"]:
                model.fit(X_train_scaled, y_train)
                y_pred = model.predict(X_test_scaled)
                if hasattr(model, "predict_proba"):
                    y_proba = model.predict_proba(X_test_scaled)[:, 1]
                else:
                    y_proba = None
            else:
                model.fit(X_train, y_train)
                y_pred = model.predict(X_test)
                if hasattr(model, "predict_proba"):
                    y_proba = model.predict_proba(X_test)[:, 1]
                else:
                    y_proba = None
            
            # Calculate metrics
            cr_dict = classification_report(y_test, y_pred, output_dict=True)
            accuracy = float(cr_dict.get("accuracy", np.nan))
            
            pos_metrics = cr_dict.get("1", {})
            precision = float(pos_metrics.get("precision", np.nan))
            recall = float(pos_metrics.get("recall", np.nan))
            f1 = float(pos_metrics.get("f1-score", np.nan))
            
            # ROC AUC
            auc = None
            if y_proba is not None:
                try:
                    auc = float(roc_auc_score(y_test, y_proba))
                except:
                    pass
            
            metrics_row = {
                "disease": disease_name,
                "model_type": model_name,
                "accuracy": accuracy,
                "roc_auc": auc,
                "precision": precision,
                "recall": recall,
                "f1_score": f1,
                "n_samples_test": int(len(y_test)),
                "n_positives_test": int(y_test.sum())
            }
            
            all_metrics.append(metrics_row)
            print(f"    Accuracy: {accuracy:.4f}, ROC-AUC: {auc:.4f if auc else 'N/A'}, F1: {f1:.4f}")
            
        except Exception as e:
            print(f"    Error training {model_name}: {e}")
            continue
    
    # Save the best Random Forest model (for production use)
    if "Random Forest" in [m["model_type"] for m in all_metrics]:
        rf_model = models["Random Forest"]
        rf_model.fit(X_train, y_train)  # Re-fit on full training set
        os.makedirs(MODELS_DIR, exist_ok=True)
        model_path = os.path.join(MODELS_DIR, f"{disease_name.lower().replace(' ', '_')}_rf_model.pkl")
        joblib.dump(rf_model, model_path)
        print(f"\n  Saved Random Forest model to {model_path}")
    
    return all_metrics


# ---------------------------------------------------------
# Generic train + save + metrics (original function for backward compatibility)
# ---------------------------------------------------------

def train_and_save_model(df: pd.DataFrame,
                         feature_cols: list,
                         label_col: str,
                         model_name: str) -> dict:
    """
    Generic trainer for one disease model:
      - df: dataframe containing features + label
      - feature_cols: list of input columns
      - label_col: name of binary label column (0/1)
      - model_name: short name to use for saving .pkl

    Returns:
      A dict with metrics summary for this model (for tables in the paper).
    """
    print(f"\n=== Training model: {model_name} (label={label_col}) ===")

    # Drop rows without label
    df_sub = df.dropna(subset=[label_col]).copy()
    df_sub[label_col] = df_sub[label_col].astype(int)

    positives = int(df_sub[label_col].sum())
    total = int(len(df_sub))
    print(f"Label distribution for {label_col}: {positives} / {total} positives")

    if positives == 0:
        print(f"[WARN] No positive samples for {label_col}. "
              f"Model {model_name} cannot be trained meaningfully.")
    elif positives < 30:
        print(f"[WARN] Very few positives ({positives}) for {label_col}; "
              "model may overfit or be unstable.")

    # Features + simple imputation (fill NaNs with 0.0)
    X = df_sub[feature_cols].fillna(0.0)
    y = df_sub[label_col]

    # 🔴 Handle single-class case (all 0 or all 1)
    unique_classes = y.unique()
    if len(unique_classes) < 2:
        print(f"[WARN] Only one class present in {label_col} (classes={unique_classes}). "
              f"Skipping training for {model_name}.")
        metrics_row = {
            "model_name": model_name,
            "label_col": label_col,
            "n_samples": int(len(y)),
            "n_positives_test": int(positives),
            "roc_auc": None,
            "accuracy": None,
            "precision_pos": None,
            "recall_pos": None,
            "f1_pos": None,
        }
        # no .pkl saved in this case
        return metrics_row

    # Normal training if both classes exist
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    rf = RandomForestClassifier(
        n_estimators=200,
        max_depth=None,
        n_jobs=-1,
        random_state=42,
        class_weight="balanced",
    )

    rf.fit(X_train, y_train)

    y_pred = rf.predict(X_test)
    y_proba = rf.predict_proba(X_test)[:, 1]

    # Text report (for console)
    print("Classification report:")
    print(classification_report(y_test, y_pred))

    # Structured metrics for paper
    metrics_row = {
        "model_name": model_name,
        "label_col": label_col,
        "n_samples": int(len(y_test)),
        "n_positives_test": int(y_test.sum()),
    }

    try:
        auc = roc_auc_score(y_test, y_proba)
        print("ROC AUC:", auc)
        metrics_row["roc_auc"] = float(auc)
    except Exception as e:
        print("Could not compute ROC AUC:", e)
        metrics_row["roc_auc"] = None

    # Use classification_report as dict to get positive-class metrics
    try:
        cr_dict = classification_report(y_test, y_pred, output_dict=True)
        # Overall accuracy
        metrics_row["accuracy"] = float(cr_dict.get("accuracy", np.nan))

        # Positive class is label "1"
        pos_metrics = cr_dict.get("1", {})
        metrics_row["precision_pos"] = float(pos_metrics.get("precision", np.nan))
        metrics_row["recall_pos"] = float(pos_metrics.get("recall", np.nan))
        metrics_row["f1_pos"] = float(pos_metrics.get("f1-score", np.nan))

    except Exception as e:
        print("Could not parse classification_report dict:", e)
        metrics_row["accuracy"] = np.nan
        metrics_row["precision_pos"] = np.nan
        metrics_row["recall_pos"] = np.nan
        metrics_row["f1_pos"] = np.nan

    # Save model
    os.makedirs(MODELS_DIR, exist_ok=True)
    model_path = os.path.join(MODELS_DIR, f"{model_name}_rf_model.pkl")
    joblib.dump(rf, model_path)
    print(f"Saved model to {model_path}")

    return metrics_row


# ---------------------------------------------------------
# Main: define disease labels + train models
# ---------------------------------------------------------

def main():
    print(f"Loading data from {DATA_PATH} ...")
    df = pd.read_csv(DATA_PATH)
    df = prepare_common_features(df)

    metrics_summary = []  # collect per-disease metrics here

    has = df.columns  # Shortcut

    # -----------------------------
    # 1️⃣ ARDS / Hypoxemic RF
    # -----------------------------
    if ("Solar8000/PLETH_SPO2" in has) and ("FIO2_frac" in has):
        df["ARDS_label"] = (
            (df["FIO2_frac"] >= 0.5) &
            (df["Solar8000/PLETH_SPO2"] <= 90) &
            (df["SF_ratio"] <= 200)
        ).astype(int)

        ards_features = [
            "Solar8000/PLETH_SPO2",
            "Solar8000/VENT_RR",
            "Solar8000/RR_CO2",
            "Solar8000/ETCO2",
            "Solar8000/INCO2",
            "FIO2_frac",
            "Solar8000/FEO2",
            "Solar8000/VENT_TV",
            "Solar8000/VENT_MV",
            "Solar8000/HR",
            "Solar8000/PLETH_HR",
            "Solar8000/NIBP_MBP",
            "Solar8000/NIBP_SBP",
            "Solar8000/NIBP_DBP",
            "Solar8000/ART_MBP",
            "Solar8000/ART_SBP",
            "Solar8000/ART_DBP",
            "age",
            "gender_M",
            "gender_F",
        ]

        for col in ards_features:
            if col not in df.columns:
                df[col] = 0.0

        metrics_row = train_and_save_model(
            df=df,
            feature_cols=ards_features,
            label_col="ARDS_label",
            model_name="ards"
        )
        metrics_summary.append(metrics_row)
    else:
        print("[WARN] Missing SpO2/FiO2 columns; skipping ARDS model.")

    # -----------------------------
    # 2️⃣ Hypercapnic Respiratory Failure
    # -----------------------------
    if ("Solar8000/ETCO2" in has) and ("Solar8000/VENT_RR" in has):
        has_vent_mv = "Solar8000/VENT_MV" in has
        if has_vent_mv:
            mv_low = df["Solar8000/VENT_MV"] <= 4.0
        else:
            mv_low = pd.Series(False, index=df.index)

        df["Hypercapnic_label"] = (
            (df["Solar8000/ETCO2"] >= 50) &      # higher threshold = more severe
            (
                (df["Solar8000/VENT_RR"] <= 10) |
                mv_low
            ) &
            (df["Solar8000/PLETH_SPO2"] <= 94)
        ).astype(int)

        hypercapnia_features = [
            "Solar8000/ETCO2",
            "Solar8000/VENT_RR",
            "Solar8000/VENT_TV",
            "Solar8000/VENT_MV",
            "Solar8000/HR",
            "Solar8000/PLETH_SPO2",
            "Solar8000/PLETH_HR",
            "MAP_combined",
            "age",
            "gender_M",
            "gender_F",
        ]

        for col in hypercapnia_features:
            if col not in df.columns:
                df[col] = 0.0

        metrics_row = train_and_save_model(
            df=df,
            feature_cols=hypercapnia_features,
            label_col="Hypercapnic_label",
            model_name="hypercapnia"
        )
        metrics_summary.append(metrics_row)
    else:
        print("[WARN] Missing ETCO2/RR columns; skipping Hypercapnic RF model.")

    # -----------------------------
    # 3️⃣ Asthma / COPD Exacerbation
    # -----------------------------
    if ("Solar8000/ETCO2" in has) and ("Solar8000/VENT_RR" in has) and ("Solar8000/VENT_TV" in has):
        df["Asthma_COPD_label"] = (
            (df["Solar8000/ETCO2"] >= 45) &
            (df["Solar8000/VENT_RR"] >= 22) &
            (df["Solar8000/VENT_TV"] <= 450)
        ).astype(int)

        asthma_features = [
            "Solar8000/ETCO2",
            "Solar8000/VENT_RR",
            "Solar8000/VENT_TV",
            "Solar8000/VENT_MV",
            "Solar8000/HR",
            "Solar8000/PLETH_SPO2",
            "Solar8000/PLETH_HR",
            "MAP_combined",
            "age",
            "gender_M",
            "gender_F",
        ]

        for col in asthma_features:
            if col not in df.columns:
                df[col] = 0.0

        metrics_row = train_and_save_model(
            df=df,
            feature_cols=asthma_features,
            label_col="Asthma_COPD_label",
            model_name="asthma_copd"
        )
        metrics_summary.append(metrics_row)
    else:
        print("[WARN] Missing ETCO2/RR/TV columns; skipping Asthma/COPD model.")

    # -----------------------------
    # 4️⃣ Pulmonary Embolism–like pattern
    # -----------------------------
    if ("Solar8000/ETCO2" in has) and ("Solar8000/PLETH_SPO2" in has) and ("MAP_combined" in has):
        df["PE_like_label"] = (
            (df["Solar8000/ETCO2"] <= 25) &
            (df["Solar8000/PLETH_SPO2"] <= 92) &
            (df["MAP_combined"] <= 65)
        ).astype(int)

        pe_features = [
            "Solar8000/ETCO2",
            "Solar8000/VENT_RR",
            "Solar8000/VENT_TV",
            "Solar8000/VENT_MV",
            "Solar8000/PLETH_SPO2",
            "FIO2_frac",
            "MAP_combined",
            "Solar8000/HR",
            "age",
            "gender_M",
            "gender_F",
        ]

        for col in pe_features:
            if col not in df.columns:
                df[col] = 0.0

        metrics_row = train_and_save_model(
            df=df,
            feature_cols=pe_features,
            label_col="PE_like_label",
            model_name="pe_like"
        )
        metrics_summary.append(metrics_row)
    else:
        print("[WARN] Missing ETCO2/SpO2/MAP; skipping PE-like model.")

    # -----------------------------
    # 5️⃣ Hypotension / Shock-like state
    # -----------------------------
    if ("MAP_combined" in has) and ("Solar8000/HR" in has):
        df["Shock_like_label"] = (
            (df["MAP_combined"] <= 60) &
            (df["Solar8000/HR"] >= 100)
        ).astype(int)

        shock_features = [
            "MAP_combined",
            "Solar8000/HR",
            "Solar8000/PLETH_HR",
            "Solar8000/PLETH_SPO2",
            "Solar8000/VENT_RR",
            "Solar8000/ETCO2",
            "age",
            "gender_M",
            "gender_F",
        ]

        for col in shock_features:
            if col not in df.columns:
                df[col] = 0.0

        metrics_row = train_and_save_model(
            df=df,
            feature_cols=shock_features,
            label_col="Shock_like_label",
            model_name="shock_like"
        )
        metrics_summary.append(metrics_row)
    else:
        print("[WARN] Missing MAP/HR; skipping Shock-like model.")

    # -----------------------------
    # 6️⃣ Sepsis / Early Septic-Shock–like pattern
    # -----------------------------
    if ("MAP_combined" in has) and ("Solar8000/HR" in has) and ("Solar8000/VENT_RR" in has):
        df["Sepsis_like_label"] = (
            (df["MAP_combined"] <= 65) &
            (df["Solar8000/HR"] >= 100) &
            (df["Solar8000/VENT_RR"] >= 22)
        ).astype(int)

        sepsis_features = [
            "MAP_combined",
            "Solar8000/NIBP_MBP",
            "Solar8000/NIBP_SBP",
            "Solar8000/NIBP_DBP",
            "Solar8000/HR",
            "Solar8000/PLETH_HR",
            "Solar8000/VENT_RR",
            "Solar8000/ETCO2",
            "Solar8000/PLETH_SPO2",
            "age",
            "gender_M",
            "gender_F",
        ]

        for col in sepsis_features:
            if col not in df.columns:
                df[col] = 0.0

        metrics_row = train_and_save_model(
            df=df,
            feature_cols=sepsis_features,
            label_col="Sepsis_like_label",
            model_name="sepsis_like"
        )
        metrics_summary.append(metrics_row)
    else:
        print("[WARN] Missing MAP/HR/RR; skipping Sepsis-like model.")

    # -----------------------------
    # 7️⃣ Hypoxia / Severe Desaturation
    # -----------------------------
    if ("Solar8000/PLETH_SPO2" in has):
        # If FiO2 available, use it; otherwise just SpO2 threshold
        if "FIO2_frac" in has:
            df["Hypoxia_label"] = (
                (df["Solar8000/PLETH_SPO2"] <= 88) &
                (df["FIO2_frac"] >= 0.4)
            ).astype(int)
        else:
            df["Hypoxia_label"] = (
                df["Solar8000/PLETH_SPO2"] <= 88
            ).astype(int)

        hypoxia_features = [
            "Solar8000/PLETH_SPO2",
            "FIO2_frac",
            "SF_ratio",
            "Solar8000/VENT_RR",
            "Solar8000/HR",
            "MAP_combined",
            "age",
            "gender_M",
            "gender_F",
        ]

        for col in hypoxia_features:
            if col not in df.columns:
                df[col] = 0.0

        metrics_row = train_and_save_model(
            df=df,
            feature_cols=hypoxia_features,
            label_col="Hypoxia_label",
            model_name="hypoxia"
        )
        metrics_summary.append(metrics_row)
    else:
        print("[WARN] Missing SpO2; skipping Hypoxia model.")

    # -----------------------------
    # 8️⃣ Hypoventilation / Apneic Events
    # -----------------------------
    if ("Solar8000/ETCO2" in has) and ("Solar8000/VENT_RR" in has):
        if "Solar8000/VENT_MV" in has:
            mv_low_hypo = df["Solar8000/VENT_MV"] <= 4.0
        else:
            mv_low_hypo = pd.Series(False, index=df.index)

        df["Hypoventilation_label"] = (
            (
                (df["Solar8000/VENT_RR"] <= 8) &
                (df["Solar8000/ETCO2"] >= 45)
            ) |
            (
                mv_low_hypo &
                (df["Solar8000/ETCO2"] >= 45)
            )
        ).astype(int)

        hypovent_features = [
            "Solar8000/ETCO2",
            "Solar8000/VENT_RR",
            "Solar8000/VENT_MV",
            "Solar8000/VENT_TV",
            "Solar8000/HR",
            "Solar8000/PLETH_SPO2",
            "MAP_combined",
            "age",
            "gender_M",
            "gender_F",
        ]

        for col in hypovent_features:
            if col not in df.columns:
                df[col] = 0.0

        metrics_row = train_and_save_model(
            df=df,
            feature_cols=hypovent_features,
            label_col="Hypoventilation_label",
            model_name="hypoventilation"
        )
        metrics_summary.append(metrics_row)
    else:
        print("[WARN] Missing ETCO2/RR; skipping Hypoventilation model.")

    # -----------------------------
    # Save metrics summary for paper
    # -----------------------------
    if metrics_summary:
        os.makedirs(MODELS_DIR, exist_ok=True)
        metrics_df = pd.DataFrame(metrics_summary)
        metrics_path = os.path.join(MODELS_DIR, "multidisease_metrics_summary.csv")
        metrics_df.to_csv(metrics_path, index=False)
        print(f"\nSaved metrics summary to {metrics_path}")
        print(metrics_df)
    else:
        print("\nNo models were trained; metrics summary not created.")


if __name__ == "__main__":
    main()
