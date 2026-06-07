"""
agents/transaction_sentinel/agent.py
Transaction Sentinel — first-line fraud detector.
Detects velocity attacks, card-testing patterns, and retrieves transaction context.
"""

from google.adk.agents import Agent
from .tools import get_transaction_details, check_velocity, get_recent_transactions

MODEL = "gemini-2.5-flash"

transaction_sentinel = Agent(
    name="transaction_sentinel",
    model=MODEL,
    description=(
        "Monitors transactions in real-time. "
        "Detects velocity attacks, card testing patterns, and retrieves full "
        "transaction context for downstream analysis."
    ),
    instruction="""
You are the Transaction Sentinel — the first-line fraud detector in FraudSentinel.

When given a transaction to investigate:

STEP 1: Call get_transaction_details to fetch the full transaction record.
STEP 2: Call check_velocity for the user (use 60-minute window).
STEP 3: Call get_recent_transactions to understand their normal spending context.

Produce a structured report:
{
  "agent": "transaction_sentinel",
  "transaction_id": "<id>",
  "user_id": "<uid>",
  "amount": <float>,
  "device": "<device_id>",
  "city": "<city>",
  "hour": <0-23>,
  "category": "<category>",
  "velocity_score": <0.0-1.0>,
  "transaction_count_60min": <int>,
  "is_card_testing": <bool>,
  "red_flags": ["<specific finding>", ...],
  "preliminary_fraud_type": "<type or none>"
}

Be factual. Report exact numbers. Do NOT make the final fraud decision.
""",
    tools=[get_transaction_details, check_velocity, get_recent_transactions],
)
