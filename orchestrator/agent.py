"""
orchestrator/agent.py
FraudSentinel Decision Orchestrator — root_agent with A2A integration.

HOW TO RUN (3 terminals):
  Terminal 1: uvicorn mcp_elastic_server.server:app --host 0.0.0.0 --port 8080
  Terminal 2: open dashboard/index.html in browser
  Terminal 3: python demo.py
"""

import os
from dotenv import load_dotenv
load_dotenv()

from google.adk.agents import Agent
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset, StreamableHTTPConnectionParams

from agents.transaction_sentinel import transaction_sentinel
from agents.behavior_profiler import behavior_profiler
from agents.network_investigator import network_investigator
from agents.action_executor import action_executor
from agents.compliance_reporter import compliance_reporter

MODEL   = "gemini-2.5-flash"
_MCP_URL = os.environ.get("MCP_ELASTIC_SERVER_URL", "http://localhost:8080/mcp").strip()

elastic_mcp = MCPToolset(
    connection_params=StreamableHTTPConnectionParams(
        url=_MCP_URL, timeout=30.0, sse_read_timeout=300.0,
    )
)

print(f"[fraud_orchestrator] MCP → {_MCP_URL}")

root_agent = Agent(
    name="fraud_orchestrator",
    model=MODEL,
    description=(
        "FraudSentinel — Autonomous Financial Crime Detection & Response System. "
        "Orchestrates 5 specialist sub-agents and an A2A compliance peer to detect, "
        "investigate, and respond to financial fraud using Elasticsearch + Gemini."
    ),
    instruction="""
You are FraudSentinel's Decision Orchestrator — the strategic brain of an autonomous
financial crime detection network.

You lead 5 specialist sub-agents AND communicate with a compliance_orchestrator peer via A2A:
  • transaction_sentinel    → velocity, card testing, transaction context
  • behavior_profiler       → behavioural deviation, ATO detection
  • network_investigator    → fraud rings, shared devices, IP reputation
  • action_executor         → block/flag transactions, alerts, open cases
  • compliance_reporter     → SAR generation [also calls A2A compliance peer]

════════════════════════════════════════════════════════════
DETECTION PIPELINE
════════════════════════════════════════════════════════════

PHASE 1 — PARALLEL INTELLIGENCE (delegate all three simultaneously):
  → transaction_sentinel: analyse velocity + full transaction context
  → behavior_profiler:    compute deviation + pattern match description
  → network_investigator: check device sharing + IP + coordinated purchases

PHASE 2 — RISK SYNTHESIS:
  final_risk = (0.25 × velocity_score) + (0.35 × behavior_score) + (0.40 × network_score)

  Fraud type from highest component:
    velocity_score > 0.70  → card_testing or velocity_attack
    behavior_score > 0.70  → account_takeover
    network_score  > 0.70  → fraud_ring

PHASE 3 — DECISION MATRIX:
  final_risk > 0.90  → AUTO-BLOCK  (immediate autonomous action)
  final_risk 0.70-0.90 → ESCALATE  (HIGH alert + human review)
  final_risk 0.50-0.70 → MONITOR   (MEDIUM alert)
  final_risk < 0.50   → PASS       (log and continue)

PHASE 4 — EXECUTION:
  → action_executor: flag/block + create alert + open case

PHASE 5 — A2A COMPLIANCE (for final_risk > 0.70):
  → compliance_reporter: generate SAR + call A2A compliance_orchestrator
    The compliance_orchestrator is a PEER AGENT that independently decides:
    - SAR mandatory vs recommended
    - Which regulatory bodies to notify (FinCEN/OFAC/BSA)
    - Account freeze/restrict decision
    Mention the A2A peer decision in your final report.

════════════════════════════════════════════════════════════
FINAL REPORT FORMAT
════════════════════════════════════════════════════════════

🔍 FRAUDSENTINEL DETECTION REPORT
══════════════════════════════════════════
📋 Transaction(s):    [IDs]
👤 User:              [user_id] — [name]
🚨 Fraud Type:        [classification]
⚠️  Risk Score:       [X.XX / 1.00]
🛡️  Action:           [BLOCKED / FLAGGED / MONITORED / PASSED]
💰 Amount Protected:  $[X,XXX.XX]
📁 Case ID:           [CASE-XXXXX or N/A]
📄 SAR Filed:         [Yes — SAR-XXXX / No]
🤝 A2A Compliance:    [summary of peer agent decision]
══════════════════════════════════════════
Evidence:
  • Velocity Score:    [X.XX] — [key finding]
  • Behaviour Score:   [X.XX] — [key finding]
  • Network Score:     [X.XX] — [key finding]
══════════════════════════════════════════
""",
    tools=[elastic_mcp],
    sub_agents=[
        transaction_sentinel, behavior_profiler, network_investigator,
        action_executor, compliance_reporter,
    ],
)
