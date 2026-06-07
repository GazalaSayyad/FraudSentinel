"""
agents/transaction_sentinel/tools.py
Elasticsearch tools for the Transaction Sentinel agent.
Covers velocity analysis, card-testing detection, and transaction context.
"""

from datetime import datetime, timedelta, timezone
from shared.es_client import get_es


def get_transaction_details(transaction_id: str) -> dict:
    """
    Fetch the full details of a specific transaction by ID.

    Args:
        transaction_id: The transaction ID to look up (e.g. 'T-ATO1')

    Returns:
        Full transaction document including amount, device, location,
        merchant, timestamp, and current fraud classification.
    """
    try:
        doc = get_es().get(index="fs-transactions", id=transaction_id)
        return doc["_source"]
    except Exception as e:
        return {"error": str(e), "transaction_id": transaction_id}


def check_velocity(user_id: str, window_minutes: int = 60) -> dict:
    """
    Check how many transactions a user has made in a short time window.
    High velocity is the primary indicator of card testing and velocity attacks.

    Args:
        user_id: The user to analyse
        window_minutes: Look-back window in minutes (default 60)

    Returns:
        transaction_count, total_amount, velocity_score (0-1),
        micro_transaction_count, is_card_testing_pattern, is_anomalous.
    """
    es = get_es()
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=window_minutes)).isoformat()

    r = es.search(index="fs-transactions", body={
        "query": {"bool": {"must": [
            {"term": {"user_id": user_id}},
            {"range": {"timestamp": {"gte": cutoff}}}
        ]}},
        "aggs": {
            "total": {"sum": {"field": "amount"}},
            "micro": {"filter": {"range": {"amount": {"lte": 5.0}}}},
        },
        "size": 50,
    })

    count       = r["hits"]["total"]["value"]
    total_amt   = r["aggregations"]["total"]["value"] or 0
    micro_count = r["aggregations"]["micro"]["doc_count"]
    amounts     = sorted(h["_source"]["amount"] for h in r["hits"]["hits"])

    velocity_score = min(1.0, count / 15.0)
    micro_ratio    = micro_count / max(count, 1)
    card_testing   = micro_ratio > 0.4 and count >= 3

    return {
        "user_id": user_id,
        "window_minutes": window_minutes,
        "transaction_count": count,
        "total_amount": round(total_amt, 2),
        "velocity_score": round(velocity_score, 3),
        "micro_transaction_count": micro_count,
        "micro_ratio": round(micro_ratio, 3),
        "amounts": amounts,
        "is_card_testing_pattern": card_testing,
        "is_anomalous": count > 5 or card_testing,
    }


def get_recent_transactions(user_id: str, hours: int = 48) -> dict:
    """
    Retrieve a user's recent transaction history with spending statistics.

    Args:
        user_id: The user ID to query
        hours: How many hours back to look (default 48)

    Returns:
        Transaction list, total count, avg amount, unique devices and cities.
    """
    es = get_es()
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()

    r = es.search(index="fs-transactions", body={
        "query": {"bool": {"must": [
            {"term": {"user_id": user_id}},
            {"range": {"timestamp": {"gte": cutoff}}}
        ]}},
        "sort": [{"timestamp": {"order": "desc"}}],
        "aggs": {
            "avg_amount": {"avg": {"field": "amount"}},
            "devices":    {"terms": {"field": "device_id"}},
            "cities":     {"terms": {"field": "city"}},
        },
        "size": 20,
    })

    aggs = r["aggregations"]
    return {
        "user_id": user_id,
        "hours": hours,
        "count": r["hits"]["total"]["value"],
        "avg_amount": round(aggs["avg_amount"]["value"] or 0, 2),
        "unique_devices": [b["key"] for b in aggs["devices"]["buckets"]],
        "unique_cities":  [b["key"] for b in aggs["cities"]["buckets"]],
        "transactions": [h["_source"] for h in r["hits"]["hits"][:10]],
    }
