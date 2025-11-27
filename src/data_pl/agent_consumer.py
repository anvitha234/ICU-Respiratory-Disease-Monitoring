# agent_consumer.py

import json
import os
import sys
import time
from collections import defaultdict, deque

from kafka import KafkaConsumer, KafkaProducer
import google.generativeai as genai


# -----------------------------
# LLM / Gemini configuration
# -----------------------------

def configure_llm():
    """Configures the Gemini API client."""
    try:
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            print("Error: GOOGLE_API_KEY environment variable not set.")
            sys.exit(1)

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.5-flash")
        print("Google Gemini model configured successfully.")
        return model
    except Exception as e:
        print(f"Error configuring LLM: {e}")
        sys.exit(1)


# -----------------------------
# Kafka helpers
# -----------------------------

def create_kafka_consumer(broker_url, input_topic):
    """Creates and returns a KafkaConsumer instance for the explained alerts topic."""
    try:
        consumer = KafkaConsumer(
            input_topic,
            bootstrap_servers=[broker_url],
            auto_offset_reset="earliest",
            enable_auto_commit=False,
            # group_id="agent-recommender-group",
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        )
        print(f"Agent Consumer connected. Listening to '{input_topic}'.")
        return consumer
    except Exception as e:
        print(f"Error connecting consumer: {e}. Is Kafka running?")
        sys.exit(1)


def create_kafka_producer(broker_url):
    """Creates and returns a KafkaProducer instance for the dashboard recommendations topic."""
    try:
        producer = KafkaProducer(
            bootstrap_servers=[broker_url],
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        )
        print("Agent Producer connected.")
        return producer
    except Exception as e:
        print(f"Error connecting producer: {e}")
        sys.exit(1)


# -----------------------------
# Helpers
# -----------------------------

def pretty_disease_name(code_name: str) -> str:
    """Map internal disease keys to human-readable names."""
    mapping = {
        "ARDS": "acute respiratory distress syndrome (ARDS) / hypoxemic respiratory failure",
        "Hypercapnic_RF": "hypercapnic respiratory failure",
        "Asthma_COPD": "asthma/COPD exacerbation with air trapping",
        "PE_like": "pulmonary embolism–like physiology",
        "Shock_like": "shock-like hypotension",
        "Hypoxia": "critical hypoxemia despite oxygen support",
        "Hypoventilation": "hypoventilation or apneic ventilatory failure",
        "Sepsis_like": "sepsis-like inflammatory response with early shock features",
    }
    return mapping.get(code_name, code_name)


def build_alerts_summary(alerts):
    """Create a compact, human-readable summary of all active alerts."""
    if not alerts:
        return "No specific disease alerts."

    lines = []
    for a in alerts:
        raw_disease = a.get("disease", "Unknown condition")
        disease = pretty_disease_name(raw_disease)
        prob = a.get("probability", 0.0)
        lines.append(f"- {disease}: {prob:.2f} probability")
    return "\n".join(lines)


def build_drivers_text(shap_explanation: dict) -> str:
    """Turn SHAP explanation dict into a short top-3 drivers text."""
    if not shap_explanation or "error" in shap_explanation:
        return "Key contributing features are not available."

    # Keys are already sorted in ml_consumer, but sort again defensively
    sorted_items = sorted(
        shap_explanation.items(),
        key=lambda item: abs(item[1]),
        reverse=True,
    )
    top_drivers = [name for name, _ in sorted_items[:3]]

    if not top_drivers:
        return "Key contributing features are not available."

    driver1 = top_drivers[0] if len(top_drivers) > 0 else "(none)"
    driver2 = top_drivers[1] if len(top_drivers) > 1 else "(none)"
    driver3 = top_drivers[2] if len(top_drivers) > 2 else "(none)"

    return f"""
    The model's top contributing factors for this primary alert are:
    1. {driver1}
    2. {driver2}
    3. {driver3}
    """


# -----------------------------
# Simple in-memory patient state
# -----------------------------

# Stores recent history per patient:
# PATIENT_HISTORY[patient_id] = deque(
#   {"timestamp": float, "prob": float, "status": str}, ...
# )
PATIENT_HISTORY = defaultdict(lambda: deque(maxlen=60))  # e.g., last 60 alerts


def update_patient_history(patient_id, primary_alert_prob, agent_status):
    """Append current state for this patient."""
    now = time.time()
    PATIENT_HISTORY[patient_id].append(
        {
            "timestamp": now,
            "prob": float(primary_alert_prob) if primary_alert_prob is not None else 0.0,
            "status": agent_status,
        }
    )


def get_risk_trend(patient_id, lookback_seconds: int = 300):
    """
    Estimate a crude trend: 'worsening', 'improving', 'stable', or 'insufficient_data'.

    lookback_seconds: how far back in time to consider (default 5 minutes).
    """
    history = PATIENT_HISTORY.get(patient_id)
    if not history or len(history) < 3:
        return "insufficient_data"

    # Filter recent history
    now = time.time()
    recent = [h for h in history if now - h["timestamp"] <= lookback_seconds]
    if len(recent) < 3:
        return "insufficient_data"

    probs = [h["prob"] for h in recent]
    if len(probs) < 2:
        return "insufficient_data"

    first = probs[0]
    last = probs[-1]

    # Simple thresholds; can be tuned
    if last > first + 0.1:
        return "worsening"
    elif last < first - 0.1:
        return "improving"
    else:
        return "stable"


# -----------------------------
# Recommendation logic
# -----------------------------

def generate_recommendation(llm_model, patient_data, alerts, primary_alert, trend_label):
    """
    Uses the LLM to generate a severity classification and
    a human-readable recommendation for a single message.

    Returns:
        (agent_status, recommendation_text)
    where:
        agent_status in {"Stable", "Concerning", "Critical", "Unknown"}
        recommendation_text starts with "Recommendation:" and < 20 words.
    """
    try:
        disease_code = primary_alert.get("disease", "High Risk ICU Condition")
        disease = pretty_disease_name(disease_code)
        prob = primary_alert.get("probability", None)
        shap_explanation = primary_alert.get("shap_explanation", {})

        # Extract common ICU vitals (safely; might be None)
        hr = patient_data.get("Solar8000/HR")
        spo2 = patient_data.get("Solar8000/PLETH_SPO2")
        fio2 = patient_data.get("Solar8000/FIO2")
        vent_rr = patient_data.get("Solar8000/VENT_RR")
        etco2 = patient_data.get("Solar8000/ETCO2")

        nibp_mbp = patient_data.get("Solar8000/NIBP_MBP")
        art_mbp = patient_data.get("Solar8000/ART_MBP")
        map_combined = patient_data.get("MAP_combined")
        mbp = map_combined if map_combined is not None else (
            art_mbp if art_mbp is not None else nibp_mbp
        )

        sf_ratio = patient_data.get("SF_ratio")

        all_alerts_text = build_alerts_summary(alerts)
        drivers_text = build_drivers_text(shap_explanation)

        prompt = f"""
        You are a safety-focused clinical decision support agent in an ICU.

        Multiple disease risk alerts have been generated by predictive models:

        {all_alerts_text}

        Primary alert (highest risk):
        - Condition: {disease}
        - Model-estimated probability: {prob}

        Key ICU monitor data (may have missing values):
        - Heart Rate (HR): {hr} bpm
        - Ventilator Respiratory Rate: {vent_rr} breaths/min
        - SpO₂ (PLETH_SPO2): {spo2} %
        - FiO₂ (inspired O₂ fraction): {fio2} %
        - ETCO₂: {etco2} mmHg
        - Mean Blood Pressure (MBP / MAP): {mbp} mmHg
        - S/F ratio (SpO₂ / FiO₂): {sf_ratio}

        Recent risk trend for this patient (over last few readings): {trend_label}

        {drivers_text}

        Your tasks:

        1. Integrate the disease risks, vitals, and trend to classify the patient's current severity as EXACTLY one of:
           - Stable
           - Concerning
           - Critical

        2. Propose ONE concise, actionable next step for the ICU team, focusing on immediate management of:
           - oxygenation,
           - ventilation,
           - hemodynamics,
           - or urgent diagnostics / escalation.

        Safety constraints:
        - When in doubt or if data is missing, err on the safer side (Concerning or Critical).
        - You are only assisting; do not override clinician judgement.

        Output format (strict):
        - Line 1: Status: <Stable|Concerning|Critical>
        - Line 2: Recommendation: <fewer than 20 words, start exactly with 'Recommendation:'>
        - Do NOT add extra lines or explanations.
        - Do NOT mention machine learning, AI, or SHAP.
        """

        response = llm_model.generate_content(prompt)
        text = response.text.strip() if response.text else ""

        # Fallback defaults
        agent_status = "Unknown"
        recommendation = (
            "Recommendation: Reassess airway, breathing, circulation; escalate support and review underlying cause immediately."
        )

        # Robust parsing
        for line in text.splitlines():
            line = line.strip()
            if line.lower().startswith("status:"):
                agent_status = line.split(":", 1)[1].strip()
            elif line.startswith("Recommendation:"):
                recommendation = line.strip()

        # Final safety checks
        if agent_status not in {"Stable", "Concerning", "Critical"}:
            agent_status = "Unknown"

        if not recommendation.startswith("Recommendation:"):
            recommendation = (
                "Recommendation: Reassess oxygenation, ventilation and hemodynamics; check monitor and equipment connections."
            )

        # Very rough length enforcement (words)
        if len(recommendation.split()) > 25:
            # Don't try to be clever; just fall back
            recommendation = (
                "Recommendation: Reassess ABCs, review underlying cause, consider escalation and urgent imaging if deterioration persists."
            )

        return agent_status, recommendation

    except Exception as e:
        print(f"Error generating recommendation: {e}")
        fallback_status = "Unknown"
        fallback_rec = (
            "Recommendation: Reassess oxygenation, ventilation and hemodynamics; "
            "check monitor and equipment connections."
        )
        return fallback_status, fallback_rec


# -----------------------------
# Main processing loop
# -----------------------------

def process_messages(consumer, producer, output_topic, llm_model):
    """Consumes alerts, generates severity + recommendations, and produces dashboard messages."""
    print("Starting Agent processing loop...")
    try:
        for message in consumer:
            data = message.value

            patient_data = data.get("patient_data", {})
            alerts = data.get("alerts", [])

            if not alerts:
                # No disease alerts; nothing to do
                continue

            # Pick the alert with the highest probability as primary
            primary_alert = max(alerts, key=lambda a: a.get("probability", 0))
            patient_id = patient_data.get("patient_id", "N/A")

            print(
                f"Agent processing primary alert for Patient {str(patient_id)[:8]}: "
                f"{primary_alert.get('disease')} (Prob: {primary_alert.get('probability')})"
            )

            # Trend based on previous states (before updating history)
            trend_label = get_risk_trend(patient_id)

            # Get status + recommendation from the LLM
            agent_status, recommendation = generate_recommendation(
                llm_model,
                patient_data,
                alerts,
                primary_alert,
                trend_label,
            )

            # Update in-memory history AFTER we compute the trend
            primary_prob = primary_alert.get("probability", 0.0)
            update_patient_history(patient_id, primary_prob, agent_status)

            dashboard_message = {
                "patient_data": patient_data,
                "alerts": alerts,  # full list of diseases & probs
                "primary_alert": {
                    "disease": primary_alert.get("disease"),
                    "probability": primary_prob,
                },
                "agent_status": agent_status,          # NEW
                "risk_trend": trend_label,             # NEW
                "agent_recommendation": recommendation,
            }

            producer.send(output_topic, value=dashboard_message)
            print(
                f"Sent to dashboard | Patient {str(patient_id)[:8]} | "
                f"Status={agent_status} | Trend={trend_label} | {recommendation}"
            )

    except KeyboardInterrupt:
        print("\nStopping Agent processing.")
    finally:
        consumer.close()
        producer.flush()
        producer.close()
        print("Agent Consumer and Producer closed.")


# -----------------------------
# Entry point
# -----------------------------

if __name__ == "__main__":
    KAFKA_BROKER = "localhost:9092"
    INPUT_TOPIC = "alerts_explained"
    OUTPUT_TOPIC = "dashboard_recommendations"

    llm_model = configure_llm()
    consumer = create_kafka_consumer(KAFKA_BROKER, INPUT_TOPIC)
    producer = create_kafka_producer(KAFKA_BROKER)

    if all([llm_model, consumer, producer]):
        process_messages(consumer, producer, OUTPUT_TOPIC, llm_model)
