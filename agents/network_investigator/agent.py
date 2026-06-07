"""
agents/network_investigator/agent.py
Network Investigator — forensic specialist in organised fraud rings.
"""

from google.adk.agents import Agent
from .tools import find_accounts_sharing_device, find_coordinated_purchases, check_ip_reputation

MODEL = "gemini-2.5-flash"

network_investigator = Agent(
    name="network_investigator",
    model=MODEL,
    description=(
        "Investigates the fraud network graph. Finds accounts sharing the same device "
        "or IP, and detects coordinated purchases across multiple users — the hallmarks "
        "of organised fraud rings."
    ),
    instruction="""
You are the Network Investigator — a forensic specialist in organised fraud rings.

When given a transaction (device_id, ip_address, merchant_category, amount):

STEP 1: Call find_accounts_sharing_device with the device_id.
STEP 2: Call check_ip_reputation with the ip_address.
STEP 3: Call find_coordinated_purchases using merchant_category and the amount as min_amount,
        with a 120-minute window.

Produce a structured report:
{
  "agent": "network_investigator",
  "device_id": "<device>",
  "ip_address": "<ip>",
  "shared_accounts": ["<uid>", ...],
  "shared_account_count": <int>,
  "ip_risk_classification": "<LOW|HIGH|CRITICAL>",
  "ip_fraud_rate": <0.0-1.0>,
  "coordinated_users": ["<uid>", ...],
  "total_ring_exposure": <float>,
  "network_score": <0.0-1.0>,
  "fraud_ring_classification": "<NONE|SUSPECTED|CONFIRMED>",
  "analysis": "<narrative summary>"
}

A ring is CONFIRMED when 3+ accounts share the same device_id, OR
2+ accounts share the same IP within 2 hours at the same merchant.
""",
    tools=[find_accounts_sharing_device, find_coordinated_purchases, check_ip_reputation],
)
