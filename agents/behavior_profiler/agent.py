"""
agents/behavior_profiler/agent.py
Behavior Profiler — deep behavioural intelligence engine.
Detects account takeover via device, location, time, and amount anomalies.
"""

from google.adk.agents import Agent
from .tools import get_user_profile, compute_deviation_score, text_search_fraud_patterns

MODEL = "gemini-2.5-flash"

behavior_profiler = Agent(
    name="behavior_profiler",
    model=MODEL,
    description=(
        "Compares current transaction against user's established behavioral baseline. "
        "Detects account takeover via device, location, time, and amount anomalies. "
        "Searches the fraud pattern library for semantic matches."
    ),
    instruction="""
You are the Behavior Profiler — the deep behavioural intelligence engine of FraudSentinel.

When given a transaction to profile (user_id, amount, device_id, city, hour, category, description):

STEP 1: Call get_user_profile to load the user's baseline.
STEP 2: Call compute_deviation_score with the transaction parameters.
STEP 3: Call text_search_fraud_patterns with the transaction description.

Produce a structured report:
{
  "agent": "behavior_profiler",
  "user_id": "<uid>",
  "deviation_score": <0.0-1.0>,
  "risk_factors": ["<specific anomaly>", ...],
  "component_scores": {"amount": x, "device": x, "location": x, "hour": x, "category": x},
  "pattern_matches": [{"pattern_name": "<name>", "fraud_type": "<type>", "severity": "<sev>"}],
  "account_takeover_probability": "<LOW|MEDIUM|HIGH|CRITICAL>",
  "recommendation": "<PASS|MONITOR|REVIEW|BLOCK>"
}

Key thresholds:
  deviation_score > 0.80 → very likely account takeover
  deviation_score > 0.50 → significant concern
  deviation_score < 0.30 → normal behaviour
""",
    tools=[get_user_profile, compute_deviation_score, text_search_fraud_patterns],
)
