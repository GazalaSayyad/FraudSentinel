"""
agents/network_investigator/tools.py
Elasticsearch tools for the Network Investigator agent.
Covers shared-device detection, coordinated purchases, and IP reputation.
"""

from datetime import datetime, timedelta, timezone
from shared.es_client import get_es


def find_accounts_sharing_device(device_id: str) -> dict:
    """
    Find all user accounts that have transacted with the same device fingerprint.
    Multiple accounts on one device is the strongest indicator of a fraud ring.

    Args:
        device_id: The device fingerprint to investigate

    Returns:
        List of user_ids sharing the device, their transaction counts,
        total amounts, and a fraud_ring_score (0-1).
    """
    r = get_es().search(index="fs-transactions", body={
        "query": {"term": {"device_id": device_id}},
        "aggs": {
            "users": {
                "terms": {"field": "user_id", "size": 50},
                "aggs": {
                    "total":     {"sum":        {"field": "amount"}},
                    "count":     {"value_count": {"field": "transaction_id"}},
                    "merchants": {"terms":       {"field": "merchant_name.raw", "size": 5}},
                }
            },
            "overall_amount": {"sum": {"field": "amount"}},
        },
        "size": 0,
    })

    accounts = [{
        "user_id":           b["key"],
        "transaction_count": b["count"]["value"],
        "total_amount":      round(b["total"]["value"], 2),
        "top_merchants":     [m["key"] for m in b["merchants"]["buckets"]],
    } for b in r["aggregations"]["users"]["buckets"]]

    n = len(accounts)
    score = min(1.0, (n - 1) * 0.4 + (n >= 3) * 0.2)

    return {
        "device_id": device_id,
        "accounts_found": n,
        "accounts": accounts,
        "total_exposure": round(r["aggregations"]["overall_amount"]["value"] or 0, 2),
        "is_fraud_ring": n > 1,
        "fraud_ring_score": round(score, 3),
        "assessment": (
            f"FRAUD RING CONFIRMED — {n} accounts" if n >= 3 else
            "SUSPICIOUS — 2 accounts on same device" if n == 2 else
            "Single account device — no ring indicator"
        ),
    }


def find_coordinated_purchases(
    time_window_minutes: int = 120,
    merchant_category: str = "electronics",
    min_amount: float = 500.0,
) -> dict:
    """
    Detect coordinated fraud rings by finding multiple users making large purchases
    in the same merchant category within a short time window.

    Args:
        time_window_minutes: How far back to look (default 120)
        merchant_category: Category to focus on (default 'electronics')
        min_amount: Minimum transaction amount to include (default 500.0)

    Returns:
        Involved users, shared devices, total financial exposure, fraud_ring_score.
    """
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=time_window_minutes)).isoformat()
    r = get_es().search(index="fs-transactions", body={
        "query": {"bool": {"must": [
            {"term":  {"merchant_category": merchant_category}},
            {"range": {"amount":    {"gte": min_amount}}},
            {"range": {"timestamp": {"gte": cutoff}}},
        ]}},
        "aggs": {
            "users":    {"terms": {"field": "user_id"}},
            "devices":  {"terms": {"field": "device_id"}},
            "exposure": {"sum":   {"field": "amount"}},
        },
        "size": 50,
    })

    users    = [b["key"] for b in r["aggregations"]["users"]["buckets"]]
    devices  = [b["key"] for b in r["aggregations"]["devices"]["buckets"]]
    exposure = r["aggregations"]["exposure"]["value"] or 0
    count    = r["hits"]["total"]["value"]
    score    = min(1.0, len(users) * 0.3 + (count / 10) * 0.2 + (len(devices) < len(users)) * 0.5)

    return {
        "window_minutes": time_window_minutes,
        "category": merchant_category,
        "transaction_count": count,
        "unique_users": users,
        "unique_devices": devices,
        "total_exposure": round(exposure, 2),
        "fraud_ring_score": round(score, 3),
        "is_coordinated": score > 0.5,
        "transactions": [h["_source"] for h in r["hits"]["hits"][:10]],
    }


def check_ip_reputation(ip_address: str) -> dict:
    """
    Check historical fraud activity associated with a given IP address.
    Proxy/Tor exit nodes (185.220.x.x, 91.108.x.x) are high-risk ranges.

    Args:
        ip_address: The IP to investigate

    Returns:
        Historical fraud rate, associated accounts, and risk classification.
    """
    r = get_es().search(index="fs-transactions", body={
        "query": {"term": {"ip_address": ip_address}},
        "aggs": {
            "users":       {"terms":  {"field": "user_id"}},
            "fraud_count": {"filter": {"term": {"is_fraud": True}}},
            "total_amt":   {"sum":    {"field": "amount"}},
        },
        "size": 0,
    })

    total      = r["hits"]["total"]["value"]
    fraud_n    = r["aggregations"]["fraud_count"]["doc_count"]
    users      = [b["key"] for b in r["aggregations"]["users"]["buckets"]]
    fraud_rate = fraud_n / max(total, 1)

    high_risk = any(
        ip_address.startswith(pfx)
        for pfx in ("185.220.", "91.108.", "185.107.", "10.8.")
    )

    return {
        "ip_address": ip_address,
        "total_transactions": total,
        "fraud_transactions": fraud_n,
        "fraud_rate": round(fraud_rate, 3),
        "associated_users": users,
        "is_high_risk_range": high_risk,
        "classification": (
            "CRITICAL" if (high_risk or fraud_rate > 0.5) else
            "HIGH"     if fraud_rate > 0.2 else "LOW"
        ),
    }
