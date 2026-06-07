"""
agents/action_executor/tools.py
Elasticsearch tools for the Action Executor agent.
Covers transaction flagging, alert creation, and case opening.
"""

import uuid
from datetime import datetime, timezone
from shared.es_client import get_es


def create_alert(
    transaction_id: str,
    user_id: str,
    alert_type: str,
    severity: str,
    description: str,
) -> dict:
    """
    Create a fraud alert in Elasticsearch for a suspicious transaction.
    Severity must be one of: LOW, MEDIUM, HIGH, CRITICAL.

    Args:
        transaction_id: The flagged transaction
        user_id: The affected user
        alert_type: card_testing | account_takeover | fraud_ring | velocity_attack
        severity: LOW | MEDIUM | HIGH | CRITICAL
        description: Why this was flagged (factual, specific)

    Returns:
        Created alert_id and assignment details.
    """
    alert_id = f"ALT-{uuid.uuid4().hex[:8].upper()}"
    doc = {
        "alert_id":       alert_id,
        "transaction_id": transaction_id,
        "user_id":        user_id,
        "alert_type":     alert_type,
        "severity":       severity,
        "timestamp":      datetime.now(timezone.utc).isoformat(),
        "status":         "OPEN",
        "action_taken":   "PENDING",
        "description":    description,
    }
    get_es().index(index="fs-alerts", id=alert_id, document=doc)
    return {"alert_id": alert_id, "severity": severity, "status": "OPEN"}


def flag_transaction(
    transaction_id: str,
    risk_score: float,
    fraud_type: str,
    is_fraud: bool,
) -> dict:
    """
    Update a transaction's risk score, fraud type, and status in Elasticsearch.
    Transactions with risk_score > 0.80 are automatically set to 'blocked'.

    Args:
        transaction_id: The transaction to update
        risk_score: Final risk score 0.0-1.0
        fraud_type: Fraud classification or 'legitimate'
        is_fraud: Whether this is confirmed fraud

    Returns:
        Confirmation with the action taken (BLOCKED / FLAGGED / APPROVED).
    """
    action = (
        "blocked" if (is_fraud and risk_score > 0.80) else
        "flagged" if is_fraud else
        "approved"
    )
    get_es().update(index="fs-transactions", id=transaction_id, body={"doc": {
        "risk_score": round(risk_score, 4),
        "fraud_type": fraud_type,
        "is_fraud":   is_fraud,
        "status":     action,
    }})
    return {
        "transaction_id": transaction_id,
        "risk_score": round(risk_score, 4),
        "action": action.upper(),
        "success": True,
    }


def open_fraud_case(
    user_id: str,
    fraud_type: str,
    risk_score: float,
    transaction_ids: list,
    amount_at_risk: float,
    summary: str,
    velocity_score: float = 0.0,
    behavior_score: float = 0.0,
    network_score: float = 0.0,
) -> dict:
    """
    Open a formal fraud investigation case in Elasticsearch.
    Should be called for all HIGH and CRITICAL severity alerts.

    Args:
        user_id: The primary affected user
        fraud_type: Type of fraud detected
        risk_score: Overall composite risk score 0-1
        transaction_ids: All transaction IDs involved in this case
        amount_at_risk: Total USD amount at risk
        summary: Clear case summary for the analyst
        velocity_score: Score from velocity analysis (0-1)
        behavior_score: Score from behavioral analysis (0-1)
        network_score: Score from network analysis (0-1)

    Returns:
        Created case_id and details.
    """
    case_id = f"CASE-{uuid.uuid4().hex[:8].upper()}"
    get_es().index(index="fs-fraud-cases", id=case_id, document={
        "case_id":         case_id,
        "user_id":         user_id,
        "detected_at":     datetime.now(timezone.utc).isoformat(),
        "fraud_type":      fraud_type,
        "risk_score":      round(risk_score, 4),
        "transaction_ids": transaction_ids,
        "amount_at_risk":  round(amount_at_risk, 2),
        "status":          "OPEN",
        "summary":         summary,
        "sar_filed":       False,
        "velocity_score":  round(velocity_score, 3),
        "behavior_score":  round(behavior_score, 3),
        "network_score":   round(network_score, 3),
    })
    return {
        "case_id": case_id,
        "fraud_type": fraud_type,
        "amount_at_risk": round(amount_at_risk, 2),
        "status": "OPEN",
    }
