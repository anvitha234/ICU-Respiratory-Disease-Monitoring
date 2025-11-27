# ml_consumer.py
import json
import os
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier  # for type hints / safety
import shap
from kafka import KafkaConsumer, KafkaProducer
import sys
import numpy as np

# -------------------------------------------------------------------
# 1. CONFIG: List all disease models here
# -------------------------------------------------------------------


MODELS_CONFIG = {
    "ARDS": {
        "model_path": "../models/ards_rf_model.pkl",
        "features": [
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
        ],
        "threshold": 0.5,
    },

    "Hypercapnic_RF": {
        "model_path": "../models/hypercapnia_rf_model.pkl",
        "features": [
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
        ],
        "threshold": 0.3,  # lower to make it more sensitive
    },

    "Asthma_COPD": {
        "model_path": "../models/asthma_copd_rf_model.pkl",
        "features": [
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
        ],
        "threshold": 0.3,  # same reason — few positives
    },

    "PE_like": {
        "model_path": "../models/pe_like_rf_model.pkl",
        "features": [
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
        ],
        "threshold": 0.5,
    },

    "Shock_like": {
        "model_path": "../models/shock_like_rf_model.pkl",
        "features": [
            "MAP_combined",
            "Solar8000/HR",
            "Solar8000/PLETH_HR",
            "Solar8000/PLETH_SPO2",
            "Solar8000/VENT_RR",
            "Solar8000/ETCO2",
            "age",
            "gender_M",
            "gender_F",
        ],
        "threshold": 0.5,
    },

    "Sepsis_like": {
        "model_path": "../models/sepsis_like_rf_model.pkl",
        "features": [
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
        ],
        "threshold": 0.5,
    },

    "Hypoxia": {
        "model_path": "../models/hypoxia_rf_model.pkl",
        "features": [
            "Solar8000/PLETH_SPO2",
            "FIO2_frac",
            "SF_ratio",
            "Solar8000/VENT_RR",
            "Solar8000/HR",
            "MAP_combined",
            "age",
            "gender_M",
            "gender_F",
        ],
        "threshold": 0.45,
    },

    "Hypoventilation": {
        "model_path": "../models/hypoventilation_rf_model.pkl",
        "features": [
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
        ],
        "threshold": 0.45,
    },
}



# -------------------------------------------------------------------
# 2. Load all models + SHAP explainers
# -------------------------------------------------------------------

def load_all_models():
    """Loads all disease models and creates SHAP explainers."""
    models = {}

    try:
        for disease, cfg in MODELS_CONFIG.items():
            path = cfg["model_path"]
            print(f"Loading model for {disease} from {path} ...")
            if not os.path.exists(path):
                print(f"[WARN] Model file for {disease} missing at {path}. Skipping this disease.")
                continue
            model = joblib.load(path)
            explainer = shap.TreeExplainer(model)

            models[disease] = {
                "model": model,
                "explainer": explainer,
                "features": cfg["features"],
                "threshold": cfg["threshold"],
            }

        print("All disease models loaded:", list(models.keys()))
        return models

    except FileNotFoundError as e:
        print(f"Error: Model file not found. Details: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Error loading models: {e}")
        sys.exit(1)


# -------------------------------------------------------------------
# 3. Kafka creation helpers
# -------------------------------------------------------------------

def create_kafka_consumer(broker_url, input_topic):
    """Creates a consumer for the enriched vitals topic."""
    try:
        consumer = KafkaConsumer(
            input_topic,
            bootstrap_servers=[broker_url],
            auto_offset_reset="earliest",
            # group_id="ml-multidisease-group",
            enable_auto_commit=False,
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        )
        print(f"ML Consumer connected. Listening to '{input_topic}'.")
        return consumer
    except Exception as e:
        print(f"Error connecting consumer: {e}")
        sys.exit(1)


def create_kafka_producer(broker_url):
    """Creates a producer for the explained alerts topic."""
    try:
        producer = KafkaProducer(
            bootstrap_servers=[broker_url],
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        )
        print("ML Producer connected.")
        return producer
    except Exception as e:
        print(f"Error connecting producer: {e}")
        sys.exit(1)


# -------------------------------------------------------------------
# 4. SHAP per disease
# -------------------------------------------------------------------

def get_shap_explanation(explainer, data_row):
    """
    Generates a SHAP explanation for a single data row.
    Handles both list- and array-shaped outputs from SHAP.
    """
    try:
        shap_values = explainer.shap_values(data_row)

        # RandomForestClassifier in SHAP often returns a list [class0, class1, ...]
        if isinstance(shap_values, list):
            # class 1 (high risk) explanations, sample 0
            shap_values_for_row = shap_values[1][0]
        else:
            # 3D array: (n_samples, n_features, n_classes)
            shap_values_for_row = shap_values[0, :, 1]

        feature_names = data_row.columns

        explanation = {
            feature: float(round(val, 3))
            for feature, val in zip(feature_names, shap_values_for_row)
        }

        sorted_explanation = sorted(
            explanation.items(),
            key=lambda item: abs(item[1]),
            reverse=True,
        )

        return dict(sorted_explanation)

    except Exception as e:
        print(f"Error generating SHAP values: {e}")
        return {"error": str(e)}


# -------------------------------------------------------------------
# 5. Main processing loop (multi-disease)
# -------------------------------------------------------------------

def process_messages(consumer, producer, output_topic, models_dict):
    """
    Consumes enriched vitals, runs multiple disease models,
    generates SHAP explanations, and publishes alerts.
    """
    print("Starting ML multi-disease processing loop...")

    try:
        for message in consumer:
            data = message.value
            df_row = pd.DataFrame([data])
            patient_id = data.get("patient_id", "N/A")

            alerts = []

            for disease, meta in models_dict.items():
                model = meta["model"]
                explainer = meta["explainer"]
                feature_cols = meta["features"]
                threshold = meta["threshold"]

                # Ensure all needed features exist
                for col in feature_cols:
                    if col not in df_row.columns:
                        df_row[col] = 0.0

                X = df_row[feature_cols]

                # Probability of class 1 (high risk for that disease)
                prob = float(model.predict_proba(X)[0][1])

                if prob >= threshold:
                    # High-risk alert for this disease
                    explanation = get_shap_explanation(explainer, X)

                    alert_entry = {
                        "disease": disease,
                        "probability": round(prob, 4),
                        "shap_explanation": explanation,
                    }
                    alerts.append(alert_entry)

                    print(
                        f"Patient {str(patient_id)[:8]}: "
                        f"HIGH RISK for {disease} (Prob: {prob:.2f})"
                    )
                else:
                    print(
                        f"Patient {str(patient_id)[:8]}: "
                        f"Low risk for {disease} (Prob: {prob:.2f})"
                    )

            # Send message regardless of alerts (for dashboard visibility)
            # If no alerts, send empty list so dashboard shows "healthy" patients too
            msg = {
                "patient_data": data,
                "alerts": alerts,  # Can be empty list
            }
            producer.send(output_topic, value=msg)

    except KeyboardInterrupt:
        print("\nStopping ML processing.")
    finally:
        consumer.close()
        producer.flush()
        producer.close()
        print("ML Consumer and Producer closed.")


# -------------------------------------------------------------------
# 6. Entry point
# -------------------------------------------------------------------

if __name__ == "__main__":
    KAFKA_BROKER = "localhost:9092"
    INPUT_TOPIC = "vitals_enriched"
    OUTPUT_TOPIC = "alerts_explained"

    models_dict = load_all_models()

    consumer = create_kafka_consumer(KAFKA_BROKER, INPUT_TOPIC)
    producer = create_kafka_producer(KAFKA_BROKER)

    if all([consumer, producer]):
        process_messages(consumer, producer, OUTPUT_TOPIC, models_dict)
