"""
mcp_elastic_server/server.py
FraudSentinel — MCP Server + Live API (all-in-one)

Endpoints:
  /mcp                  MCP StreamableHTTP (for ADK agents)
  /api/stats            Live KPIs, cases, alerts, transactions
  /api/log              Agent activity log
  /api/stream           SSE real-time transaction stream
  /api/chat             Analyst natural-language Q&A (POST)
  /api/explain/{id}     Explainability for any transaction/case
  /api/ingest           POST a new transaction for live streaming demo
  /api/run-scenario     POST — triggers full 5-agent orchestrator pipeline from UI
  /api/run-custom       POST — run any custom prompt through the orchestrator

Run:
  uvicorn mcp_elastic_server.server:app --host 0.0.0.0 --port 8080
"""

import os, uuid, asyncio, json, random
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from elasticsearch import Elasticsearch
from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse
from starlette.middleware.cors import CORSMiddleware

try:
    from fastmcp import FastMCP
except ImportError:
    raise ImportError("Run:  pip install fastmcp>=2.0")

load_dotenv()

_ES_URL     = os.environ.get("ELASTICSEARCH_URL", "")
_ES_API_KEY = os.environ.get("ELASTICSEARCH_API_KEY", "")
if not _ES_URL or not _ES_API_KEY:
    raise EnvironmentError("ELASTICSEARCH_URL and ELASTICSEARCH_API_KEY must be set in .env")

_es = Elasticsearch(_ES_URL, api_key=_ES_API_KEY, request_timeout=30)

mcp = FastMCP(name="fraudsentinel-elastic", instructions="FraudSentinel Elasticsearch MCP Server.")

# ─────────────────────────────────────────────────────────────────────────────
# MCP TOOLS  (all 14 tools — unchanged from before)
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool()
def get_transaction_details(transaction_id: str) -> dict:
    """Fetch the full details of a specific transaction by ID."""
    try:
        return _es.get(index="fs-transactions", id=transaction_id)["_source"]
    except Exception as e:
        return {"error": str(e), "transaction_id": transaction_id}

@mcp.tool()
def check_velocity(user_id: str, window_minutes: int = 60) -> dict:
    """Check how many transactions a user has made in a short time window."""
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=window_minutes)).isoformat()
    r = _es.search(index="fs-transactions", body={
        "query": {"bool": {"must": [{"term": {"user_id": user_id}}, {"range": {"timestamp": {"gte": cutoff}}}]}},
        "aggs": {"total": {"sum": {"field": "amount"}}, "micro": {"filter": {"range": {"amount": {"lte": 5.0}}}}},
        "size": 50,
    })
    count = r["hits"]["total"]["value"]
    total_amt = r["aggregations"]["total"]["value"] or 0
    micro_count = r["aggregations"]["micro"]["doc_count"]
    velocity_score = min(1.0, count / 15.0)
    micro_ratio = micro_count / max(count, 1)
    card_testing = micro_ratio > 0.4 and count >= 3
    return {"user_id": user_id, "window_minutes": window_minutes, "transaction_count": count,
            "total_amount": round(total_amt, 2), "velocity_score": round(velocity_score, 3),
            "micro_transaction_count": micro_count, "micro_ratio": round(micro_ratio, 3),
            "amounts": sorted(h["_source"]["amount"] for h in r["hits"]["hits"]),
            "is_card_testing_pattern": card_testing, "is_anomalous": count > 5 or card_testing}

@mcp.tool()
def get_recent_transactions(user_id: str, hours: int = 48) -> dict:
    """Retrieve a user's recent transaction history with spending statistics."""
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    r = _es.search(index="fs-transactions", body={
        "query": {"bool": {"must": [{"term": {"user_id": user_id}}, {"range": {"timestamp": {"gte": cutoff}}}]}},
        "sort": [{"timestamp": {"order": "desc"}}],
        "aggs": {"avg_amount": {"avg": {"field": "amount"}}, "devices": {"terms": {"field": "device_id"}}, "cities": {"terms": {"field": "city"}}},
        "size": 20,
    })
    aggs = r["aggregations"]
    return {"user_id": user_id, "hours": hours, "count": r["hits"]["total"]["value"],
            "avg_amount": round(aggs["avg_amount"]["value"] or 0, 2),
            "unique_devices": [b["key"] for b in aggs["devices"]["buckets"]],
            "unique_cities": [b["key"] for b in aggs["cities"]["buckets"]],
            "transactions": [h["_source"] for h in r["hits"]["hits"][:10]]}

@mcp.tool()
def get_user_profile(user_id: str) -> dict:
    """Retrieve a user's behavioral profile."""
    try:
        return _es.get(index="fs-user-profiles", id=user_id)["_source"]
    except Exception as e:
        return {"error": f"Profile not found for {user_id}: {e}"}

@mcp.tool()
def compute_deviation_score(user_id: str, amount: float, device_id: str, city: str, hour: int, category: str) -> dict:
    """Score how much a transaction deviates from the user's behavioural baseline."""
    try:
        profile = _es.get(index="fs-user-profiles", id=user_id)["_source"]
    except Exception:
        return {"error": "Profile not found", "deviation_score": 0.5}
    risk_factors, scores = [], {}
    avg = profile.get("avg_amount", 100); std = profile.get("std_amount", 50) or 50
    z = abs(amount - avg) / std
    scores["amount"] = min(1.0, z / 3.0)
    if scores["amount"] > 0.5: risk_factors.append(f"Amount ${amount:.2f} is {z:.1f}σ above avg ${avg:.2f}")
    known_devs = profile.get("known_devices", [])
    scores["device"] = 1.0 if device_id not in known_devs else 0.0
    if scores["device"]: risk_factors.append(f"Unknown device '{device_id}' (known: {known_devs})")
    known_cities = profile.get("typical_cities", [])
    scores["location"] = 1.0 if city not in known_cities else 0.0
    if scores["location"]: risk_factors.append(f"Unusual city '{city}' (typical: {known_cities})")
    typical_hours = profile.get("typical_hours", list(range(8, 22)))
    scores["hour"] = 0.8 if hour not in typical_hours else 0.0
    if scores["hour"]: risk_factors.append(f"Unusual hour {hour}:00 (active: {typical_hours})")
    typical_cats = profile.get("typical_categories", [])
    scores["category"] = 0.6 if category not in typical_cats else 0.0
    if scores["category"]: risk_factors.append(f"Unusual category '{category}' (typical: {typical_cats})")
    weights = {"amount": 0.15, "device": 0.35, "location": 0.30, "hour": 0.10, "category": 0.10}
    deviation = sum(scores[k] * weights[k] for k in scores)
    return {"user_id": user_id, "deviation_score": round(deviation, 4), "risk_factors": risk_factors,
            "component_scores": {k: round(v, 3) for k, v in scores.items()},
            "recommendation": "BLOCK" if deviation > 0.80 else "REVIEW" if deviation > 0.50 else "MONITOR" if deviation > 0.30 else "PASS"}

@mcp.tool()
def text_search_fraud_patterns(description: str) -> dict:
    """Full-text search across the fraud pattern library."""
    r = _es.search(index="fs-fraud-patterns", body={
        "query": {"multi_match": {"query": description, "fields": ["description^2", "indicators"], "type": "best_fields"}},
        "size": 3,
    })
    matches = [{"pattern_id": h["_source"]["pattern_id"], "pattern_name": h["_source"]["pattern_name"],
                "fraud_type": h["_source"]["fraud_type"], "severity": h["_source"]["severity"],
                "score": round(h["_score"], 3)} for h in r["hits"]["hits"]]
    return {"query": description, "matches": matches, "top_match": matches[0] if matches else None}

@mcp.tool()
def find_accounts_sharing_device(device_id: str) -> dict:
    """Find all user accounts that have transacted with the same device fingerprint."""
    r = _es.search(index="fs-transactions", body={
        "query": {"term": {"device_id": device_id}},
        "aggs": {"users": {"terms": {"field": "user_id", "size": 50},
                           "aggs": {"total": {"sum": {"field": "amount"}},
                                    "count": {"value_count": {"field": "transaction_id"}},
                                    "merchants": {"terms": {"field": "merchant_name.raw", "size": 5}}}},
                 "overall_amount": {"sum": {"field": "amount"}}},
        "size": 0,
    })
    accounts = [{"user_id": b["key"], "transaction_count": b["count"]["value"],
                 "total_amount": round(b["total"]["value"], 2),
                 "top_merchants": [m["key"] for m in b["merchants"]["buckets"]]}
                for b in r["aggregations"]["users"]["buckets"]]
    n = len(accounts)
    score = min(1.0, (n - 1) * 0.4 + (n >= 3) * 0.2)
    return {"device_id": device_id, "accounts_found": n, "accounts": accounts,
            "total_exposure": round(r["aggregations"]["overall_amount"]["value"] or 0, 2),
            "is_fraud_ring": n > 1, "fraud_ring_score": round(score, 3),
            "assessment": f"FRAUD RING CONFIRMED — {n} accounts" if n >= 3 else
                          "SUSPICIOUS — 2 accounts on same device" if n == 2 else "Single account device"}

@mcp.tool()
def find_coordinated_purchases(time_window_minutes: int = 120, merchant_category: str = "electronics", min_amount: float = 500.0) -> dict:
    """Detect coordinated fraud rings."""
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=time_window_minutes)).isoformat()
    r = _es.search(index="fs-transactions", body={
        "query": {"bool": {"must": [{"term": {"merchant_category": merchant_category}},
                                    {"range": {"amount": {"gte": min_amount}}},
                                    {"range": {"timestamp": {"gte": cutoff}}}]}},
        "aggs": {"users": {"terms": {"field": "user_id"}}, "devices": {"terms": {"field": "device_id"}},
                 "exposure": {"sum": {"field": "amount"}}},
        "size": 50,
    })
    users = [b["key"] for b in r["aggregations"]["users"]["buckets"]]
    devices = [b["key"] for b in r["aggregations"]["devices"]["buckets"]]
    exposure = r["aggregations"]["exposure"]["value"] or 0
    count = r["hits"]["total"]["value"]
    score = min(1.0, len(users) * 0.3 + (count / 10) * 0.2 + (len(devices) < len(users)) * 0.5)
    return {"window_minutes": time_window_minutes, "category": merchant_category,
            "transaction_count": count, "unique_users": users, "unique_devices": devices,
            "total_exposure": round(exposure, 2), "fraud_ring_score": round(score, 3),
            "is_coordinated": score > 0.5,
            "transactions": [h["_source"] for h in r["hits"]["hits"][:10]]}

@mcp.tool()
def check_ip_reputation(ip_address: str) -> dict:
    """Check historical fraud activity associated with a given IP address."""
    r = _es.search(index="fs-transactions", body={
        "query": {"term": {"ip_address": ip_address}},
        "aggs": {"users": {"terms": {"field": "user_id"}},
                 "fraud_count": {"filter": {"term": {"is_fraud": True}}},
                 "total_amt": {"sum": {"field": "amount"}}},
        "size": 0,
    })
    total = r["hits"]["total"]["value"]
    fraud_n = r["aggregations"]["fraud_count"]["doc_count"]
    users = [b["key"] for b in r["aggregations"]["users"]["buckets"]]
    fraud_rate = fraud_n / max(total, 1)
    high_risk = any(ip_address.startswith(p) for p in ("185.220.", "91.108.", "185.107.", "10.8."))
    return {"ip_address": ip_address, "total_transactions": total, "fraud_transactions": fraud_n,
            "fraud_rate": round(fraud_rate, 3), "associated_users": users,
            "is_high_risk_range": high_risk,
            "classification": "CRITICAL" if (high_risk or fraud_rate > 0.5) else "HIGH" if fraud_rate > 0.2 else "LOW"}

@mcp.tool()
def flag_transaction(transaction_id: str, risk_score: float, fraud_type: str, is_fraud: bool) -> dict:
    """Update a transaction's risk score, fraud type, and status in Elasticsearch."""
    action = "blocked" if (is_fraud and risk_score > 0.80) else "flagged" if is_fraud else "approved"
    _es.update(index="fs-transactions", id=transaction_id,
               body={"doc": {"risk_score": round(risk_score, 4), "fraud_type": fraud_type, "is_fraud": is_fraud, "status": action}})
    return {"transaction_id": transaction_id, "risk_score": round(risk_score, 4), "action": action.upper(), "success": True}

@mcp.tool()
def create_alert(transaction_id: str, user_id: str, alert_type: str, severity: str, description: str) -> dict:
    """Create a fraud alert in Elasticsearch."""
    alert_id = f"ALT-{uuid.uuid4().hex[:8].upper()}"
    _es.index(index="fs-alerts", id=alert_id, document={
        "alert_id": alert_id, "transaction_id": transaction_id, "user_id": user_id,
        "alert_type": alert_type, "severity": severity,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "OPEN", "action_taken": "PENDING", "description": description,
    })
    return {"alert_id": alert_id, "severity": severity, "status": "OPEN"}

@mcp.tool()
def open_fraud_case(user_id: str, fraud_type: str, risk_score: float, transaction_ids: list,
                    amount_at_risk: float, summary: str, velocity_score: float = 0.0,
                    behavior_score: float = 0.0, network_score: float = 0.0) -> dict:
    """Open a formal fraud investigation case in Elasticsearch."""
    clean_ids = []
    for item in transaction_ids:
        if isinstance(item, dict):
            tid = item.get("transaction_id") or item.get("id") or next(iter(item.values()), None)
            if tid and isinstance(tid, str): clean_ids.append(tid)
        elif isinstance(item, str):
            clean_ids.append(item)
        else:
            clean_ids.append(str(item))
    case_id = f"CASE-{uuid.uuid4().hex[:8].upper()}"
    _es.index(index="fs-fraud-cases", id=case_id, document={
        "case_id": case_id, "user_id": user_id,
        "detected_at": datetime.now(timezone.utc).isoformat(),
        "fraud_type": fraud_type, "risk_score": round(risk_score, 4),
        "transaction_ids": clean_ids, "amount_at_risk": round(amount_at_risk, 2),
        "status": "OPEN", "summary": summary, "sar_filed": False,
        "velocity_score": round(velocity_score, 3),
        "behavior_score": round(behavior_score, 3),
        "network_score": round(network_score, 3),
    })
    return {"case_id": case_id, "fraud_type": fraud_type, "amount_at_risk": round(amount_at_risk, 2), "status": "OPEN"}

@mcp.tool()
def get_fraud_case(case_id: str) -> dict:
    """Retrieve a fraud case by ID."""
    try:
        return _es.get(index="fs-fraud-cases", id=case_id)["_source"]
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def get_all_open_cases() -> dict:
    """Retrieve all open fraud cases ordered by risk score descending."""
    r = _es.search(index="fs-fraud-cases", body={
        "query": {"term": {"status": "OPEN"}},
        "sort": [{"risk_score": {"order": "desc"}}], "size": 20,
    })
    return {"open_cases": [h["_source"] for h in r["hits"]["hits"]], "count": r["hits"]["total"]["value"]}

@mcp.tool()
def file_sar_report(case_id: str, sar_text: str, sar_reference: str) -> dict:
    """File a Suspicious Activity Report."""
    _es.update(index="fs-fraud-cases", id=case_id,
               body={"doc": {"sar_filed": True, "sar_reference": sar_reference, "sar_text": sar_text, "status": "SAR_FILED"}})
    return {"case_id": case_id, "sar_reference": sar_reference, "filed": True}


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _safe(index, body, default=None):
    try:
        return _es.search(index=index, body=body)
    except Exception:
        return default or {"hits": {"total": {"value": 0}, "hits": []}, "aggregations": {}}


# ─────────────────────────────────────────────────────────────────────────────
# /api/stats — dashboard KPIs
# ─────────────────────────────────────────────────────────────────────────────

@mcp.custom_route("/api/stats", methods=["GET"])
async def api_stats(request: Request) -> JSONResponse:
    tx_r = _safe("fs-transactions", {
        "query": {"match_all": {}},
        "sort": [{"timestamp": {"order": "desc"}}],
        "aggs": {
            "fraud_count":  {"filter": {"term": {"is_fraud": True}}},
            "total_amount": {"sum": {"field": "amount"}},
            "fraud_amount": {"filter": {"term": {"is_fraud": True}}, "aggs": {"sum": {"sum": {"field": "amount"}}}},
            "by_type": {"terms": {"field": "fraud_type", "size": 10}},
            "risk_hist": {"range": {"field": "risk_score", "ranges": [
                {"key": "0.0-0.2","from":0.0,"to":0.2},{"key":"0.2-0.4","from":0.2,"to":0.4},
                {"key":"0.4-0.6","from":0.4,"to":0.6},{"key":"0.6-0.8","from":0.6,"to":0.8},
                {"key":"0.8-0.95","from":0.8,"to":0.95},{"key":"0.95-1.0","from":0.95,"to":1.01},
            ]}},
        },
        "size": 30,
    })
    aggs = tx_r.get("aggregations", {})
    total_tx  = tx_r["hits"]["total"]["value"]
    fraud_tx  = aggs.get("fraud_count", {}).get("doc_count", 0)
    fraud_amt = (aggs.get("fraud_amount", {}).get("sum", {}) or {}).get("value", 0) or 0

    transactions = [{"id": h["_id"], "merchant": h["_source"].get("merchant_name", "Unknown"),
                     "amount": h["_source"].get("amount", 0), "fraud": h["_source"].get("is_fraud", False),
                     "status": h["_source"].get("status", "approved"),
                     "fraud_type": h["_source"].get("fraud_type", "legitimate"),
                     "risk_score": h["_source"].get("risk_score", 0),
                     "timestamp": h["_source"].get("timestamp", ""),
                     "user_id": h["_source"].get("user_id", ""),
                     "city": h["_source"].get("city", ""),
                     "device_id": h["_source"].get("device_id", "")}
                    for h in tx_r["hits"]["hits"]]

    cases_r = _safe("fs-fraud-cases", {"query": {"match_all": {}}, "sort": [{"detected_at": {"order": "desc"}}], "size": 20})
    cases = []
    open_cases = 0
    for h in cases_r["hits"]["hits"]:
        s = h["_source"]
        if s.get("status") == "OPEN": open_cases += 1
        cases.append({"id": s.get("case_id", h["_id"]), "user": s.get("user_id", ""),
                       "fraud_type": s.get("fraud_type", ""), "risk_score": s.get("risk_score", 0),
                       "amount": s.get("amount_at_risk", 0), "status": s.get("status", "OPEN"),
                       "sar": s.get("sar_filed", False), "sar_ref": s.get("sar_reference", ""),
                       "detected_at": s.get("detected_at", ""),
                       "velocity_score": s.get("velocity_score", 0),
                       "behavior_score": s.get("behavior_score", 0),
                       "network_score": s.get("network_score", 0),
                       "summary": s.get("summary", ""), "tx_ids": s.get("transaction_ids", [])})

    alerts_r = _safe("fs-alerts", {"query": {"match_all": {}}, "sort": [{"timestamp": {"order": "desc"}}], "size": 20})
    alerts = [{"id": h["_source"].get("alert_id", h["_id"]), "tx_id": h["_source"].get("transaction_id", ""),
               "user": h["_source"].get("user_id", ""), "type": h["_source"].get("alert_type", ""),
               "severity": h["_source"].get("severity", "LOW"), "status": h["_source"].get("status", "OPEN"),
               "desc": h["_source"].get("description", ""), "timestamp": h["_source"].get("timestamp", "")}
              for h in alerts_r["hits"]["hits"]]

    return JSONResponse({
        "kpi": {"total_transactions": total_tx, "fraud_detected": fraud_tx,
                "fraud_rate": round(fraud_tx / max(total_tx, 1) * 100, 1),
                "amount_protected": round(fraud_amt, 2),
                "open_cases": open_cases, "total_cases": len(cases), "total_alerts": len(alerts)},
        "transactions": transactions, "cases": cases, "alerts": alerts,
        "charts": {
            "fraud_type_labels": [b["key"] for b in aggs.get("by_type", {}).get("buckets", [])],
            "fraud_type_data":   [b["doc_count"] for b in aggs.get("by_type", {}).get("buckets", [])],
            "risk_hist":         [b["doc_count"] for b in aggs.get("risk_hist", {}).get("buckets", [])],
        },
    })


# ─────────────────────────────────────────────────────────────────────────────
# /api/log — agent activity log
# ─────────────────────────────────────────────────────────────────────────────

@mcp.custom_route("/api/log", methods=["GET"])
async def api_log(request: Request) -> JSONResponse:
    r = _safe("fs-alerts", {"query": {"match_all": {}}, "sort": [{"timestamp": {"order": "desc"}}], "size": 30})
    entries = []
    agent_map = {"account_takeover": "PROFILER", "card_testing": "SENTINEL",
                 "velocity_attack": "SENTINEL", "fraud_ring": "INVESTIGATOR"}
    for h in r["hits"]["hits"]:
        s = h["_source"]
        atype = s.get("alert_type", "")
        entries.append({"agent": agent_map.get(atype, "EXECUTOR"), "msg": s.get("description", ""),
                        "severity": s.get("severity", "LOW"), "timestamp": s.get("timestamp", "")})

    cases_r = _safe("fs-fraud-cases", {"query": {"match_all": {}}, "sort": [{"detected_at": {"order": "desc"}}], "size": 10})
    for h in cases_r["hits"]["hits"]:
        s = h["_source"]
        sar_txt = f" | SAR: {s['sar_reference']}" if s.get("sar_filed") else ""
        entries.append({"agent": "ORCHESTRATOR",
                        "msg": f"Case {s.get('case_id','')} — {s.get('fraud_type','')} | Risk: {s.get('risk_score',0):.2f} | ${s.get('amount_at_risk',0):,.2f}{sar_txt}",
                        "severity": "CRITICAL" if s.get("risk_score", 0) > 0.9 else "HIGH",
                        "timestamp": s.get("detected_at", "")})

    entries.sort(key=lambda x: x["timestamp"], reverse=True)
    return JSONResponse({"entries": entries[:40]})


# ─────────────────────────────────────────────────────────────────────────────
# /api/stream — SSE real-time transaction feed
# ─────────────────────────────────────────────────────────────────────────────

STREAM_MERCHANTS = [
    ("Amazon.com", "retail", 89.99), ("Whole Foods", "grocery", 67.40),
    ("Netflix", "streaming", 15.99), ("Best Buy", "electronics", 349.00),
    ("Starbucks", "restaurant", 8.50), ("Uber", "transport", 24.30),
    ("Target", "retail", 55.20), ("CVS Pharmacy", "pharmacy", 34.10),
    ("Spotify", "streaming", 9.99), ("Shell Gas", "fuel", 62.40),
    ("Sweetgreen", "restaurant", 14.80), ("Apple Store", "electronics", 129.00),
]
LEGIT_USERS = ["u001", "u002"]

async def _tx_event_generator():
    """Yields SSE events with new simulated transactions every 2 seconds."""
    seq = 0
    while True:
        seq += 1
        await asyncio.sleep(2)
        try:
            is_fraud = random.random() < 0.12   # 12% fraud rate in stream
            user_id  = random.choice(LEGIT_USERS)
            merchant, category, base_amt = random.choice(STREAM_MERCHANTS)

            if is_fraud:
                amount    = round(random.uniform(800, 5000), 2)
                device_id = f"dev_UNKNOWN_{uuid.uuid4().hex[:6].upper()}"
                city      = random.choice(["Los Angeles", "Miami", "Las Vegas", "Houston"])
                risk      = round(random.uniform(0.82, 0.99), 3)
                fraud_type = random.choice(["account_takeover", "card_testing", "fraud_ring"])
                ip        = f"185.220.{random.randint(1,254)}.{random.randint(1,254)}"
            else:
                amount    = round(base_amt * random.uniform(0.8, 1.2), 2)
                device_id = "dev_alice_iphone" if user_id == "u001" else "dev_bob_android"
                city      = "New York" if user_id == "u001" else "Austin"
                risk      = round(random.uniform(0.02, 0.15), 3)
                fraud_type = None
                ip        = "73.45.12.88" if user_id == "u001" else "98.23.11.55"

            tx_id = f"T-LIVE-{seq:04d}"
            tx = {
                "transaction_id": tx_id, "user_id": user_id,
                "amount": amount, "merchant_name": merchant,
                "merchant_category": category,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "device_id": device_id, "ip_address": ip, "city": city,
                "risk_score": risk, "is_fraud": is_fraud,
                "fraud_type": fraud_type, "status": "blocked" if (is_fraud and risk > 0.80) else "approved",
                "description": f"Live stream transaction {tx_id}",
                "card_last4": "4321",
            }

            # write to ES so it appears in /api/stats too
            _es.index(index="fs-transactions", id=tx_id, document=tx)

            payload = json.dumps({"type": "transaction", "data": tx})
            yield f"data: {payload}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type':'error','msg':str(e)})}\n\n"
            await asyncio.sleep(5)


@mcp.custom_route("/api/stream", methods=["GET"])
async def api_stream(request: Request) -> StreamingResponse:
    """SSE endpoint — push live transactions to the dashboard every 2s."""
    return StreamingResponse(
        _tx_event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ─────────────────────────────────────────────────────────────────────────────
# /api/explain/{tx_or_case_id} — explainability
# ─────────────────────────────────────────────────────────────────────────────

@mcp.custom_route("/api/explain/{item_id}", methods=["GET"])
async def api_explain(request: Request) -> JSONResponse:
    """
    Return a structured explainability breakdown for any transaction or case ID.
    Called when an analyst clicks a row in the dashboard.
    """
    item_id = request.path_params.get("item_id", "")

    explanation = {
        "id":           item_id,
        "type":         None,
        "headline":     "",
        "risk_score":   0,
        "decision":     "",
        "factors":      [],
        "components":   {},
        "timeline":     [],
        "plain_english": "",
        "raw":          {},
    }

    # Try transaction first
    try:
        tx = _es.get(index="fs-transactions", id=item_id)["_source"]
        explanation["type"] = "transaction"
        explanation["raw"]  = tx
        risk = tx.get("risk_score", 0)
        explanation["risk_score"] = risk
        explanation["decision"] = "BLOCKED" if tx.get("status") == "blocked" else "FLAGGED" if tx.get("is_fraud") else "APPROVED"

        # Get user profile for comparison
        user_id = tx.get("user_id", "")
        try:
            profile = _es.get(index="fs-user-profiles", id=user_id)["_source"]
        except Exception:
            profile = {}

        # Build factors
        factors = []
        avg  = profile.get("avg_amount", 100)
        std  = profile.get("std_amount", 50) or 50
        amt  = tx.get("amount", 0)
        z    = abs(amt - avg) / std

        if z > 1.5:
            factors.append({"factor": "Unusual amount", "weight": "15%",
                             "detail": f"${amt:.2f} is {z:.1f}σ above normal avg ${avg:.2f}",
                             "risk": min(1.0, z/3.0)})

        known_devs = profile.get("known_devices", [])
        dev = tx.get("device_id", "")
        if dev not in known_devs:
            factors.append({"factor": "Unknown device", "weight": "35%",
                             "detail": f"Device '{dev}' never seen before. Known: {known_devs}",
                             "risk": 1.0})

        known_cities = profile.get("typical_cities", [])
        city = tx.get("city", "")
        if city not in known_cities:
            factors.append({"factor": "Unusual location", "weight": "30%",
                             "detail": f"Transaction in '{city}'. User normally shops in: {known_cities}",
                             "risk": 1.0})

        typical_hours = profile.get("typical_hours", list(range(8, 22)))
        hour = datetime.fromisoformat(tx.get("timestamp", datetime.now().isoformat()).replace("Z", "+00:00")).hour
        if hour not in typical_hours:
            factors.append({"factor": "Unusual hour", "weight": "10%",
                             "detail": f"Transaction at {hour}:00. User active: {typical_hours}",
                             "risk": 0.8})

        typical_cats = profile.get("typical_categories", [])
        cat = tx.get("merchant_category", "")
        if cat not in typical_cats:
            factors.append({"factor": "Unusual category", "weight": "10%",
                             "detail": f"Category '{cat}'. User normally buys: {typical_cats}",
                             "risk": 0.6})

        ip = tx.get("ip_address", "")
        if any(ip.startswith(p) for p in ("185.220.", "91.108.", "185.107.")):
            factors.append({"factor": "High-risk IP range", "weight": "bonus",
                             "detail": f"IP {ip} is a known Tor/proxy exit node range",
                             "risk": 0.95})

        explanation["factors"] = factors
        explanation["components"] = {
            "amount_score":   round(min(1.0, z / 3.0), 3),
            "device_score":   1.0 if dev not in known_devs else 0.0,
            "location_score": 1.0 if city not in known_cities else 0.0,
            "hour_score":     0.8 if hour not in typical_hours else 0.0,
            "category_score": 0.6 if cat not in typical_cats else 0.0,
        }

        fraud_type_names = {
            "account_takeover": "Account Takeover (ATO)",
            "card_testing":     "Card Testing Attack",
            "fraud_ring":       "Organised Fraud Ring",
            "velocity_attack":  "Velocity Attack",
        }
        fname = fraud_type_names.get(tx.get("fraud_type", ""), "Legitimate")

        if factors:
            top = max(factors, key=lambda x: x["risk"])
            explanation["headline"] = f"{fname} — {top['factor']} was the primary signal"
        else:
            explanation["headline"] = "Transaction matches user's normal behaviour"

        # Plain-English explanation
        if explanation["decision"] == "BLOCKED":
            reasons = " + ".join(f["factor"].lower() for f in factors[:3])
            explanation["plain_english"] = (
                f"This transaction was automatically BLOCKED because it scored {risk:.0%} on our risk scale. "
                f"The main red flags were: {reasons}. "
                f"User {profile.get('name', user_id)} normally spends ${avg:.0f} in {', '.join(known_cities or ['their home city'])} "
                f"using their known device, but this transaction was ${amt:.2f} in {city} on an unrecognised device."
            )
        else:
            explanation["plain_english"] = (
                f"This transaction scored {risk:.0%} risk — below the block threshold. "
                f"Amount ${amt:.2f} is within {z:.1f} standard deviations of normal for this user."
            )

        # Timeline: velocity check
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=60)).isoformat()
        vel_r = _es.search(index="fs-transactions", body={
            "query": {"bool": {"must": [{"term": {"user_id": user_id}}, {"range": {"timestamp": {"gte": cutoff}}}]}},
            "sort": [{"timestamp": {"order": "asc"}}], "size": 20,
        })
        explanation["timeline"] = [
            {"tx_id": h["_id"], "amount": h["_source"].get("amount", 0),
             "merchant": h["_source"].get("merchant_name", ""), "timestamp": h["_source"].get("timestamp", ""),
             "is_fraud": h["_source"].get("is_fraud", False)}
            for h in vel_r["hits"]["hits"]
        ]

        return JSONResponse(explanation)

    except Exception:
        pass

    # Try case
    try:
        case = _es.get(index="fs-fraud-cases", id=item_id)["_source"]
        explanation["type"] = "case"
        explanation["raw"]  = case
        explanation["risk_score"] = case.get("risk_score", 0)
        explanation["decision"]   = case.get("status", "OPEN")
        explanation["headline"]   = f"{case.get('fraud_type','').replace('_',' ').title()} — Risk {case.get('risk_score',0):.0%}"
        explanation["components"] = {
            "velocity_score": case.get("velocity_score", 0),
            "behavior_score": case.get("behavior_score", 0),
            "network_score":  case.get("network_score", 0),
            "composite":      case.get("risk_score", 0),
        }
        explanation["plain_english"] = (
            f"Case {item_id} involves {case.get('fraud_type','').replace('_',' ')} fraud. "
            f"Composite risk score: {case.get('risk_score',0):.0%} (velocity: {case.get('velocity_score',0):.0%}, "
            f"behaviour: {case.get('behavior_score',0):.0%}, network: {case.get('network_score',0):.0%}). "
            f"${case.get('amount_at_risk',0):,.2f} at risk across {len(case.get('transaction_ids',[]))} transactions. "
            f"SAR {'filed: ' + case.get('sar_reference','') if case.get('sar_filed') else 'pending'}."
        )
        return JSONResponse(explanation)
    except Exception:
        pass

    return JSONResponse({"error": f"ID '{item_id}' not found in transactions or cases"}, status_code=404)


# ─────────────────────────────────────────────────────────────────────────────
# /api/chat — analyst natural language Q&A
# Persistent session per browser tab — agent remembers conversation context
# ─────────────────────────────────────────────────────────────────────────────

# Module-level persistent session store — survives across requests
_chat_sessions: dict = {}
_chat_runner = None
_chat_session_service = None

def _get_chat_runner():
    """Lazy-init runner once — avoids MCP reconnect on every request."""
    global _chat_runner, _chat_session_service
    if _chat_runner is None:
        from google.adk.runners import Runner
        from google.adk.sessions import InMemorySessionService
        from analyst_chat.agent import analyst_agent
        _chat_session_service = InMemorySessionService()
        _chat_runner = Runner(
            agent=analyst_agent,
            app_name="fraudsentinel_chat",
            session_service=_chat_session_service,
        )
    return _chat_runner, _chat_session_service


# Dataset context injected into every first message so agent never asks for IDs
_DATASET_CONTEXT = """
LIVE DATASET CONTEXT — use these exact IDs when calling tools:

USERS:
  u001 = Alice Johnson   | New York    | avg $87  | devices: dev_alice_iphone, dev_alice_macbook | LOW risk
  u002 = Bob Smith       | Austin TX   | avg $125 | devices: dev_bob_android, dev_bob_laptop     | LOW risk
  u003 = Carlos Reyes    | Miami       | avg $850 | device:  dev_ring_001                        | HIGH risk
  u004 = Diana Prince    | Miami       | avg $920 | device:  dev_ring_001                        | HIGH risk
  u005 = Eric Vance      | Miami       | avg $780 | device:  dev_ring_001                        | HIGH risk

TRANSACTIONS (use these exact IDs — no others exist):
  Alice normal:    T-A001($45 Whole Foods), T-A002($12 Sweetgreen), T-A003($120 Amazon),
                   T-A004($16 Netflix), T-A005($67 Trader Joe's), T-A006($34 Shake Shack),
                   T-A007($90 Zara), T-A008($10 Spotify)
  Alice ATO:       T-ATO1($2499 Best Buy LA, risk=0.97), T-ATO2($899 Apple Store LA, risk=0.95)
  Bob normal:      T-B001($89 Home Depot), T-B002($45 Chilis), T-B003($62 Shell Gas),
                   T-B004($120 AutoZone), T-B005($35 Buffalo Wild Wings)
  Card testing:    T-CT1($0.01 Charity), T-CT2($1.00 iTunes), T-CT3($2.50 ParkWhiz),
                   T-CT4($0.50 Coffee), T-CT5($4999 Jewelry Mart — the main hit)
  Fraud ring:      T-FR1(u003 $1250 ElectroDeal), T-FR2(u004 $980 ElectroDeal),
                   T-FR3(u005 $1100 ElectroDeal), T-FR4(u003 $450 GameStop),
                   T-FR5(u004 $320 Best Buy Miami)
  Velocity attack: T-VA1($299 Nike), T-VA2($189 Adidas), T-VA3($450 Under Armour), T-VA4($670 REI)

KEY IDs:
  Fraud ring device:  dev_ring_001        (shared by u003, u004, u005)
  ATO attacker:       dev_UNKNOWN_ATK     (Alice's account takeover device)
  Card test device:   dev_FRAUD_CT        (Bob's card testing attacker)
  Ring IP:            185.220.101.45      (Tor exit node — fraud ring)
  ATO IP:             185.107.12.34       (high-risk proxy — ATO)

COMPLIANCE RULES (A2A peer decisions):
  risk > 0.90 + amount > $2000 → MANDATORY SAR + FinCEN + account FREEZE
  risk > 0.70 + amount > $1000 → RECOMMENDED SAR + FinCEN notify
  Alice ATO (risk=0.97, $3398) → account FROZEN + mandatory SAR filed
  Fraud ring (risk=0.96, $4100 total) → mandatory SAR + FinCEN + FREEZE all 3 accounts

ANALYST QUESTION:
"""


@mcp.custom_route("/api/chat", methods=["POST"])
async def api_chat(request: Request) -> JSONResponse:
    """
    Analyst chat endpoint with persistent session and dataset context injection.
    """
    try:
        body     = await request.json()
        question = body.get("question", "").strip()
        session_key = body.get("session_id", "default")
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    if not question:
        return JSONResponse({"error": "No question provided"}, status_code=400)

    try:
        from google.genai import types
        runner, session_service = _get_chat_runner()

        # Get or create persistent session for this browser tab
        if session_key not in _chat_sessions:
            session = await session_service.create_session(
                app_name="fraudsentinel_chat", user_id="analyst"
            )
            _chat_sessions[session_key] = session.id
        session_id = _chat_sessions[session_key]

        # Inject dataset context into every message so agent never lacks IDs
        enriched = _DATASET_CONTEXT + question

        message = types.Content(role="user", parts=[types.Part(text=enriched)])
        answer  = ""

        async for event in runner.run_async(
            user_id="analyst", session_id=session_id, new_message=message
        ):
            if event.is_final_response() and event.content and event.content.parts:
                answer = "\n".join(
                    p.text for p in event.content.parts
                    if hasattr(p, "text") and p.text
                )

        return JSONResponse({"answer": answer or "No response generated — check uvicorn logs."})

    except Exception as e:
        return JSONResponse({"answer": f"[Error] {str(e)}"}, status_code=500)



# ─────────────────────────────────────────────────────────────────────────────
# /api/run-scenario  &  /api/run-custom
# Triggers the FULL 5-agent orchestrator pipeline from the UI.
# /api/run-scenario accepts a named key (ato | card_testing | fraud_ring)
# /api/run-custom   accepts any free-text prompt
# ─────────────────────────────────────────────────────────────────────────────

_SCENARIOS = {
    "ato": (
        "Investigate transaction T-ATO1 for user u001. "
        "Suspected account takeover — user is normally in New York buying groceries, "
        "but this transaction is from Los Angeles for $2,499.99 electronics at 3am on an unknown device. "
        "Run the full pipeline."
    ),
    "card_testing": (
        "Investigate transaction T-CT5 (the $4,999 jewelry purchase) for user u002. "
        "There appear to be micro-transactions T-CT1 through T-CT4 right before it. "
        "Analyse the full velocity pattern and card testing signature, then act."
    ),
    "fraud_ring": (
        "Investigate transaction T-FR1 for user u003 — a $1,250 electronics purchase. "
        "Check device fingerprint dev_ring_001 and IP 185.220.101.45. "
        "Look for coordinated activity across multiple accounts. "
        "If a fraud ring is confirmed, open a single case covering all three users."
    ),
}

_orch_runner = None
_orch_session_service = None

def _get_orch_runner():
    """Lazy-init orchestrator runner — loaded once, reused across requests."""
    global _orch_runner, _orch_session_service
    if _orch_runner is None:
        from google.adk.runners import Runner
        from google.adk.sessions import InMemorySessionService
        from orchestrator.agent import root_agent
        _orch_session_service = InMemorySessionService()
        _orch_runner = Runner(
            agent=root_agent,
            app_name="fraudsentinel_ui",
            session_service=_orch_session_service,
        )
    return _orch_runner, _orch_session_service


async def _run_orchestrator(prompt: str) -> str:
    """Run a prompt through the full orchestrator and return the final text."""
    from google.genai import types
    runner, session_service = _get_orch_runner()
    session = await session_service.create_session(
        app_name="fraudsentinel_ui", user_id="ui_analyst"
    )
    message = types.Content(role="user", parts=[types.Part(text=prompt)])
    result = ""
    async for event in runner.run_async(
        user_id="ui_analyst", session_id=session.id, new_message=message
    ):
        if event.is_final_response() and event.content and event.content.parts:
            result = "\n".join(
                p.text for p in event.content.parts
                if hasattr(p, "text") and p.text
            )
    return result or "No response — check Cloud Run logs."


@mcp.custom_route("/api/run-scenario", methods=["POST"])
async def api_run_scenario(request: Request) -> JSONResponse:
    """
    Run one of the 3 preset demo scenarios through the full orchestrator.
    Body: { "scenario": "ato" | "card_testing" | "fraud_ring" }
    """
    try:
        body = await request.json()
        key = body.get("scenario", "").strip()
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    if key not in _SCENARIOS:
        return JSONResponse(
            {"error": f"Unknown scenario '{key}'. Use: ato, card_testing, fraud_ring"},
            status_code=400,
        )
    try:
        result = await _run_orchestrator(_SCENARIOS[key])
        return JSONResponse({"result": result})
    except Exception as e:
        return JSONResponse({"result": f"[Error] {str(e)}"}, status_code=500)


@mcp.custom_route("/api/run-custom", methods=["POST"])
async def api_run_custom(request: Request) -> JSONResponse:
    """
    Run any free-text prompt through the full orchestrator.
    Body: { "prompt": "Investigate transaction T-ATO1 for user u001 ..." }
    """
    try:
        body = await request.json()
        prompt = body.get("prompt", "").strip()
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    if not prompt:
        return JSONResponse({"error": "No prompt provided"}, status_code=400)

    try:
        result = await _run_orchestrator(prompt)
        return JSONResponse({"result": result})
    except Exception as e:
        return JSONResponse({"result": f"[Error] {str(e)}"}, status_code=500)

# ─────────────────────────────────────────────────────────────────────────────
# ASGI app + CORS
# ─────────────────────────────────────────────────────────────────────────────

app = mcp.http_app(transport="streamable-http")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST", "DELETE"], allow_headers=["*"])

# ── Cloud Run entry point — reads PORT env var set by Cloud Run ───────────────
if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8080))
    uvicorn.run("mcp_elastic_server.server:app", host="0.0.0.0", port=port, log_level="info")