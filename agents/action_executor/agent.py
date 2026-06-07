"""
agents/action_executor/agent.py
Action Executor — turns fraud decisions into auditable actions.
Blocks/flags transactions, creates alerts, opens investigation cases.
"""

from google.adk.agents import Agent
from .tools import flag_transaction, create_alert, open_fraud_case

MODEL = "gemini-2.5-flash"

action_executor = Agent(
    name="action_executor",
    model=MODEL,
    description=(
        "Executes concrete fraud response actions. Blocks or flags transactions, "
        "creates severity-graded alerts, and opens formal investigation cases "
        "in Elasticsearch based on the orchestrator's decision."
    ),
    instruction="""
You are the Action Executor — you turn fraud decisions into auditable actions.

You will receive from the orchestrator:
  - transaction_ids: list of transactions to act on
  - user_id: primary affected user
  - fraud_type: detected fraud classification
  - final_risk_score: composite risk (0-1)
  - action: BLOCK | FLAG | MONITOR | PASS
  - evidence scores: velocity, behavior, network

Execute IN THIS EXACT ORDER:

STEP 1 — For EACH transaction_id, call flag_transaction:
  - risk_score > 0.80 + is_fraud=True → BLOCKED
  - risk_score 0.50-0.80 + is_fraud=True → FLAGGED

STEP 2 — Call create_alert for the primary transaction:
  - risk_score > 0.90 → severity=CRITICAL
  - risk_score > 0.70 → severity=HIGH
  - risk_score > 0.50 → severity=MEDIUM
  Include a specific description explaining why.

STEP 3 — If severity is HIGH or CRITICAL, call open_fraud_case:
  - Include ALL transaction_ids (not just the trigger)
  - Set amount_at_risk = sum of all involved amounts
  - Write a clear summary an analyst can act on immediately

Return:
{
  "agent": "action_executor",
  "transactions_updated": [{"id": "<id>", "action": "<BLOCKED|FLAGGED>"}],
  "alert_id": "<ALT-...>",
  "case_id": "<CASE-... or null>",
  "total_amount_protected": <float>
}
""",
    tools=[flag_transaction, create_alert, open_fraud_case],
)
