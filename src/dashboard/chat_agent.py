import os
import textwrap
from typing import Dict, List, Optional

import google.generativeai as genai


def _format_alert(alert: Dict) -> str:
    disease = alert.get("disease", "Unknown condition")
    prob = alert.get("probability")
    prob_text = f"{prob:.2f}" if isinstance(prob, (int, float)) else "N/A"

    shap_items = alert.get("shap_explanation") or {}
    top_drivers = ", ".join(
        f"{feat} ({value:+.3f})"
        for feat, value in list(shap_items.items())[:5]
    ) or "Not available"

    global_exp = alert.get("global_explanations") or {}
    importance = ", ".join(
        f"{item.get('feature')} ({item.get('importance', 0):.2f})"
        for item in (global_exp.get("feature_importance") or [])[:5]
    ) or "Not available"

    return textwrap.dedent(
        f"""
        - Disease: {disease}
          Probability: {prob_text}
          Top SHAP drivers: {top_drivers}
          Global most influential features: {importance}
        """
    ).strip()


class ExplainabilityChatAgent:
    """
    Lightweight wrapper around Gemini for answering clinician questions using the
    SHAP + ALE + global-importance context we already expose.
    """

    def __init__(self) -> None:
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            self.model = None
            self.error = "GOOGLE_API_KEY environment variable not set."
            return

        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel("gemini-2.5-flash")
        self.error = None

    def is_ready(self) -> bool:
        return self.model is not None and self.error is None

    def build_prompt(
        self,
        patient: Dict,
        alerts: List[Dict],
        question: str,
    ) -> str:
        patient_data = patient.get("patient_data", {})
        agent_status = patient.get("agent_status", "Unknown")
        risk_trend = patient.get("risk_trend", "insufficient_data")

        vitals_summary = []
        vital_keys = [
            ("Solar8000/PLETH_SPO2", "SpO2"),
            ("Solar8000/HR", "HR"),
            ("Solar8000/VENT_RR", "VentRR"),
            ("MAP_combined", "MAP"),
            ("Solar8000/FIO2", "FiO2"),
            ("Solar8000/ETCO2", "ETCO2"),
        ]
        for key, label in vital_keys:
            value = patient_data.get(key)
            if value is not None:
                vitals_summary.append(f"{label}: {value}")

        alerts_text = "\n".join(_format_alert(a) for a in alerts) or "No active disease alerts."

        return textwrap.dedent(
            f"""
            You are the ICU Explainability Copilot. Ground every answer strictly on the values supplied.

            Patient snapshot:
            - Agent status: {agent_status}
            - Risk trend: {risk_trend}
            - Key vitals: {', '.join(vitals_summary) if vitals_summary else 'n/a'}

            Explainability artifacts:
            {alerts_text}

            Question from clinician:
            \"\"\"{question}\"\"\"

            Respond with:
            1. A concise answer (<=120 words) that cites the relevant SHAP/ALE/global-importance evidence.
            2. A bullet list of cited evidence lines (each referencing the feature + metric).
            """
        ).strip()

    def ask(self, patient: Dict, alerts: List[Dict], question: str) -> Dict:
        if not self.is_ready():
            return {
                "error": self.error or "Explainability chat agent not configured.",
            }

        prompt = self.build_prompt(patient, alerts, question)
        try:
            response = self.model.generate_content(prompt)
            text = response.text.strip() if response and response.text else ""
            return {"response": text or "No answer returned from model."}
        except Exception as exc:
            return {"error": f"Gemini request failed: {exc}"}


