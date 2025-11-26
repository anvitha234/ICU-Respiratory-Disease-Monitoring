# train_multidisease_models.py

import os
import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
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
    """
    df = df.copy()

    # FiO2 fraction
    if "Solar8000/FIO2" in df.columns:
        df["FIO2_frac"] = df["Solar8000/FIO2"] / 100.0
    else:
        df["FIO2_frac"] = None

    # Avoid divide-by-zero
    df.loc[df["FIO2_frac"] <= 0, "FIO2_frac"] = None

    # SpO2 / FiO2 = SF ratio
    if "Solar8000/PLETH_SPO2" in df.columns:
        df["SF_ratio"] = df["Solar8000/PLETH_SPO2"] / df["FIO2_frac"]
    else:
        df["SF_ratio"] = None

    # Combined MAP from arterial or non-invasive
    art_col = "Solar8000/ART_MBP"
    nibp_col = "Solar8000/NIBP_MBP"
    df["MAP_combined"] = None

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

    # Age fallback
    if "age" not in df.columns:
        df["age"] = 0

    return df


# ---------------------------------------------------------
# Generic train + save
# ---------------------------------------------------------

def train_and_save_model(df: pd.DataFrame,
                         feature_cols: list,
                         label_col: str,
                         model_name: str):
    """
    Generic trainer for one disease model:
      - df: dataframe containing features + label
      - feature_cols: list of input columns
      - label_col: name of binary label column (0/1)
      - model_name: short name to use for saving .pkl
    """
    print(f"\n=== Training model: {model_name} (label={label_col}) ===")

    # Drop rows without label
    df_sub = df.dropna(subset=[label_col]).copy()
    df_sub[label_col] = df_sub[label_col].astype(int)

    positives = df_sub[label_col].sum()
    total = len(df_sub)
    print(f"Label distribution for {label_col}: {positives} / {total} positives")

    if positives == 0:
        print(f"[WARN] No positive samples for {label_col}. "
              f"Model {model_name} will not be very useful. Consider relaxing thresholds.")
    elif positives < 30:
        print(f"[WARN] Very few positives ({positives}) for {label_col}; "
              "model may overfit or be unstable.")

    X = df_sub[feature_cols]
    y = df_sub[label_col]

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

    print("Classification report:")
    print(classification_report(y_test, y_pred))

    try:
        auc = roc_auc_score(y_test, y_proba)
        print("ROC AUC:", auc)
    except Exception as e:
        print("Could not compute ROC AUC:", e)

    os.makedirs(MODELS_DIR, exist_ok=True)
    model_path = os.path.join(MODELS_DIR, f"{model_name}_rf_model.pkl")
    joblib.dump(rf, model_path)
    print(f"Saved model to {model_path}")


# ---------------------------------------------------------
# Main: define disease labels + train models
# ---------------------------------------------------------

def main():
    print(f"Loading data from {DATA_PATH} ...")
    df = pd.read_csv(DATA_PATH)
    df = prepare_common_features(df)

    # Shortcuts for column existence
    has = df.columns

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

        train_and_save_model(
            df=df,
            feature_cols=ards_features,
            label_col="ARDS_label",
            model_name="ards"
        )
    else:
        print("[WARN] Missing SpO2/FiO2 columns; skipping ARDS model.")

    # -----------------------------
    # 2️⃣ Hypercapnic Respiratory Failure
    # -----------------------------
    if ("Solar8000/ETCO2" in has) and ("Solar8000/VENT_RR" in has):
        df["Hypercapnic_label"] = (
            (df["Solar8000/ETCO2"] >= 45) &
            (
                (df["Solar8000/VENT_RR"] <= 10) |
                (("Solar8000/VENT_MV" in has) and (df["Solar8000/VENT_MV"] <= 4.0))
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

        train_and_save_model(
            df=df,
            feature_cols=hypercapnia_features,
            label_col="Hypercapnic_label",
            model_name="hypercapnia"
        )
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

        train_and_save_model(
            df=df,
            feature_cols=asthma_features,
            label_col="Asthma_COPD_label",
            model_name="asthma_copd"
        )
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

        train_and_save_model(
            df=df,
            feature_cols=pe_features,
            label_col="PE_like_label",
            model_name="pe_like"
        )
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

        train_and_save_model(
            df=df,
            feature_cols=shock_features,
            label_col="Shock_like_label",
            model_name="shock_like"
        )
    else:
        print("[WARN] Missing MAP/HR; skipping Shock-like model.")


if __name__ == "__main__":
    main()
