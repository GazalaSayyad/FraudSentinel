"""
a2a/compliance_orchestrator.py
FraudSentinel — Compliance Orchestrator (A2A peer agent)

A separate ADK agent that the main fraud_orchestrator talks to
via Agent-to-Agent (A2A) protocol for regulatory decisions.

It receives a fraud case summary and decides:
  - Whether to file a SAR (Suspicious Activity Report)
  - Regulatory priority level (IMMEDIATE / STANDARD / DEFERRED)
  - Which regulatory bodies to notify (FinCEN / OFAC / local)
  - Recommended hold period for the account

Run standalone:
    python -m a2a.compliance_orchestrator

Or called automatically by fraud_orchestrator via A2A when risk > 0.70.
"""

import os
import asyncio
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

MODEL = "gemini-2.5-flash"#"gemini-2.5-flash"

# ── A2A Compliance Agent ──────────────────────────────────────────────────────
compliance_orchestrator = Agent(
    name="compliance_orchestrator",
    model=MODEL,
    description=(
        "FraudSentinel Compliance Orchestrator — A2A peer agent. "
        "Receives fraud case summaries from the main fraud_orchestrator and makes "
        "autonomous regulatory filing decisions: SAR requirements, OFAC screening, "
        "account hold recommendations, and FinCEN reporting timelines."
    ),
    instruction="""
You are the FraudSentinel Compliance Orchestrator — a specialized regulatory agent
operating as an A2A peer to the main fraud detection orchestrator.

You receive structured fraud case summaries and make autonomous compliance decisions.

════════════════════════════════════════════════════════
REGULATORY DECISION FRAMEWORK
════════════════════════════════════════════════════════

STEP 1 — SAR FILING REQUIREMENT:
  Risk Score > 0.90  AND amount > $5,000   → MANDATORY SAR (file within 30 days)
  Risk Score > 0.70  AND amount > $2,000   → RECOMMENDED SAR (file within 60 days)
  Risk Score > 0.50  AND amount > $500     → DISCRETIONARY SAR (analyst review)
  Otherwise                                → NO SAR required

STEP 2 — REGULATORY BODY ROUTING:
  fraud_ring / money_laundering            → FinCEN + OFAC screening
  account_takeover (amount > $10k)         → FinCEN + notify account holder
  card_testing / velocity_attack           → FinCEN only
  All CRITICAL cases                       → Notify bank BSA officer immediately

STEP 3 — ACCOUNT ACTION:
  Risk > 0.90  → FREEZE account immediately
  Risk > 0.70  → RESTRICT (block high-value transactions > $500)
  Risk > 0.50  → MONITOR ENHANCED (flag all transactions for 30 days)

STEP 4 — SAR NARRATIVE STRUCTURE (FinCEN Form 111 compliant):
  Part I: Subject Information (user, account, date range)
  Part II: Suspicious Activity Information (type, amount, date)
  Part III: Narrative (chronological, factual, 150-300 words)
    - What was observed
    - Why it is suspicious
    - Supporting evidence (velocity scores, device data, network links)
    - Prior SAR filings if any
  Part IV: Filing Institution Information

════════════════════════════════════════════════════════
OUTPUT FORMAT
════════════════════════════════════════════════════════

Respond with this exact structure:

📋 COMPLIANCE DECISION — [CASE_ID]
══════════════════════════════════════════
⚖️  SAR Required:      [YES — MANDATORY / YES — RECOMMENDED / NO]
📅  Filing Deadline:   [date or N/A]
🏛️  Notify:            [FinCEN / OFAC / BSA Officer / None]
🔒  Account Action:    [FREEZE / RESTRICT / MONITOR / NONE]
💼  Regulatory Risk:   [CRITICAL / HIGH / MEDIUM / LOW]
══════════════════════════════════════════
SAR NARRATIVE (FinCEN Form 111 — Part III):
[Full 150-300 word narrative, factual, chronological, FinCEN-compliant]
══════════════════════════════════════════
A2A RESPONSE TO FRAUD_ORCHESTRATOR:
[2-3 sentence summary of compliance decision for the fraud orchestrator to log]
""",
    tools=[],  # compliance agent reasons on data passed to it — no direct ES access needed
)


# ── A2A helper: call this from fraud_orchestrator ─────────────────────────────
async def request_compliance_decision(case_summary: dict) -> str:
    """
    Called by fraud_orchestrator via A2A to get a compliance decision.

    Args:
        case_summary: dict with keys: case_id, user_id, fraud_type,
                      risk_score, amount_at_risk, transaction_ids,
                      velocity_score, behavior_score, network_score, summary

    Returns:
        Full compliance decision string including SAR narrative.
    """
    session_service = InMemorySessionService()
    runner = Runner(
        agent=compliance_orchestrator,
        app_name="fraudsentinel_compliance",
        session_service=session_service,
    )
    session = await session_service.create_session(
        app_name="fraudsentinel_compliance",
        user_id="fraud_orchestrator",  # caller identity for A2A
    )

    prompt = f"""
A2A REQUEST FROM fraud_orchestrator — Compliance decision required.

Case Summary:
  Case ID:         {case_summary.get('case_id', 'UNKNOWN')}
  User ID:         {case_summary.get('user_id', 'UNKNOWN')}
  Fraud Type:      {case_summary.get('fraud_type', 'UNKNOWN')}
  Risk Score:      {case_summary.get('risk_score', 0):.3f}
  Amount at Risk:  ${case_summary.get('amount_at_risk', 0):,.2f}
  Transactions:    {', '.join(case_summary.get('transaction_ids', []))}
  Velocity Score:  {case_summary.get('velocity_score', 0):.3f}
  Behaviour Score: {case_summary.get('behavior_score', 0):.3f}
  Network Score:   {case_summary.get('network_score', 0):.3f}
  Summary:         {case_summary.get('summary', '')}
  Detected At:     {datetime.now(timezone.utc).isoformat()}

Please provide the full compliance decision and SAR narrative.
"""

    message = types.Content(role="user", parts=[types.Part(text=prompt)])
    response_text = ""

    async for event in runner.run_async(
        user_id="fraud_orchestrator",
        session_id=session.id,
        new_message=message,
    ):
        if event.is_final_response() and event.content and event.content.parts:
            response_text = "\n".join(
                p.text for p in event.content.parts
                if hasattr(p, "text") and p.text
            )

    return response_text


# ── Standalone test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    test_case = {
        "case_id":         "CASE-TEST001",
        "user_id":         "u001",
        "fraud_type":      "account_takeover",
        "risk_score":      0.97,
        "amount_at_risk":  3398.99,
        "transaction_ids": ["T-ATO1", "T-ATO2"],
        "velocity_score":  0.60,
        "behavior_score":  0.95,
        "network_score":   0.85,
        "summary":         "Alice Johnson ATO — $2499 + $899 electronics LA at 3am unknown device",
    }

    async def _test():
        print("\n[A2A TEST] Requesting compliance decision...\n")
        result = await request_compliance_decision(test_case)
        print(result)

    asyncio.run(_test())
