"""
agents/behavior_profiler/tools.py
Elasticsearch tools for the Behavior Profiler agent.
Covers user baseline loading, deviation scoring, and fraud pattern matching.
"""

from shared.es_client import get_es


def get_user_profile(user_id: str) -> dict:
    """
    Retrieve a user's behavioral profile — their established spending baseline.

    Args:
        user_id: The user ID to look up

    Returns:
        Full behavioral profile or error if user not found.
    """
    try:
        doc = get_es().get(index="fs-user-profiles", id=user_id)
        return doc["_source"]
    except Exception as e:
        return {"error": f"Profile not found for {user_id}: {e}"}


def compute_deviation_score(
    user_id: str,
    amount: float,
    device_id: str,
    city: str,
    hour: int,
    category: str,
) -> dict:
    """
    Score how much a transaction deviates from the user's behavioural baseline.
    High scores indicate account takeover.

    Args:
        user_id: The user whose profile to compare against
        amount: Transaction amount in USD
        device_id: Device fingerprint used for the transaction
        city: City where the transaction occurred
        hour: Hour of day (0-23)
        category: Merchant category (e.g. 'electronics', 'grocery')

    Returns:
        deviation_score (0.0 normal → 1.0 extreme), risk_factors list,
        component scores, and recommendation.
    """
    try:
        profile = get_es().get(index="fs-user-profiles", id=user_id)["_source"]
    except Exception:
        return {"error": "Profile not found", "deviation_score": 0.5}

    risk_factors = []
    scores = {}

    # 1. Amount anomaly (z-score capped at 3σ)
    avg = profile.get("avg_amount", 100)
    std = profile.get("std_amount", 50) or 50
    z = abs(amount - avg) / std
    scores["amount"] = min(1.0, z / 3.0)
    if scores["amount"] > 0.5:
        risk_factors.append(f"Amount ${amount:.2f} is {z:.1f}σ above normal avg ${avg:.2f}")

    # 2. Device familiarity
    known_devs = profile.get("known_devices", [])
    scores["device"] = 1.0 if device_id not in known_devs else 0.0
    if scores["device"]:
        risk_factors.append(f"Unknown device '{device_id}' (known: {known_devs})")

    # 3. Location anomaly
    known_cities = profile.get("typical_cities", [])
    scores["location"] = 1.0 if city not in known_cities else 0.0
    if scores["location"]:
        risk_factors.append(f"Unusual city '{city}' (typical: {known_cities})")

    # 4. Time-of-day anomaly
    typical_hours = profile.get("typical_hours", list(range(8, 22)))
    scores["hour"] = 0.8 if hour not in typical_hours else 0.0
    if scores["hour"]:
        risk_factors.append(f"Unusual hour {hour}:00 (active typically: {typical_hours})")

    # 5. Category anomaly
    typical_cats = profile.get("typical_categories", [])
    scores["category"] = 0.6 if category not in typical_cats else 0.0
    if scores["category"]:
        risk_factors.append(f"Unusual category '{category}' (typical: {typical_cats})")

    # Weighted composite
    weights = {"amount": 0.15, "device": 0.35, "location": 0.30, "hour": 0.10, "category": 0.10}
    deviation = sum(scores[k] * weights[k] for k in scores)

    recommendation = (
        "BLOCK — extreme deviation, likely account takeover"    if deviation > 0.80 else
        "REVIEW — significant deviation, analyst review needed" if deviation > 0.50 else
        "MONITOR — minor deviation, proceed with caution"       if deviation > 0.30 else
        "PASS — within normal behavioural range"
    )

    return {
        "user_id": user_id,
        "deviation_score": round(deviation, 4),
        "risk_factors": risk_factors,
        "component_scores": {k: round(v, 3) for k, v in scores.items()},
        "recommendation": recommendation,
    }


def text_search_fraud_patterns(description: str) -> dict:
    """
    Full-text search across the fraud pattern library to find known patterns
    that match a transaction's description.

    Args:
        description: The transaction description text to match

    Returns:
        Top matching fraud patterns with their type, severity, and relevance score.
    """
    r = get_es().search(index="fs-fraud-patterns", body={
        "query": {
            "multi_match": {
                "query": description,
                "fields": ["description^2", "indicators"],
                "type": "best_fields",
            }
        },
        "size": 3,
    })

    matches = [{
        "pattern_id":   h["_source"]["pattern_id"],
        "pattern_name": h["_source"]["pattern_name"],
        "fraud_type":   h["_source"]["fraud_type"],
        "severity":     h["_source"]["severity"],
        "score":        round(h["_score"], 3),
    } for h in r["hits"]["hits"]]

    return {
        "query": description,
        "matches": matches,
        "top_match": matches[0] if matches else None,
    }
