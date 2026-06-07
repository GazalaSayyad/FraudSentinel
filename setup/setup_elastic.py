"""
setup/setup_elastic.py  — Run ONCE before starting agents.
Creates all 6 Elasticsearch indices and seeds a rich, realistic dataset:
  - 5 users (2 normal, 3 fraud ring members)
  - 40+ transactions across 4 fraud scenarios
  - 5 fraud patterns (ELSER-ready descriptions)
  - Extra normal history to make deviations more meaningful

Run:
  python setup/setup_elastic.py
"""

import os
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from elasticsearch import Elasticsearch, helpers
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

load_dotenv()
console = Console()

es = Elasticsearch(
    os.environ["ELASTICSEARCH_URL"],
    api_key=os.environ["ELASTICSEARCH_API_KEY"],
    request_timeout=60,
)

# ── Index Mappings ─────────────────────────────────────────────────────────────
INDICES = {
    "fs-transactions": {"mappings": {"properties": {
        "transaction_id": {"type":"keyword"}, "user_id": {"type":"keyword"},
        "amount": {"type":"float"}, "currency": {"type":"keyword"},
        "merchant_name": {"type":"text","fields":{"raw":{"type":"keyword"}}},
        "merchant_category": {"type":"keyword"}, "timestamp": {"type":"date"},
        "device_id": {"type":"keyword"}, "ip_address": {"type":"ip"},
        "city": {"type":"keyword"}, "country": {"type":"keyword"},
        "lat": {"type":"float"}, "lon": {"type":"float"},
        "status": {"type":"keyword"}, "risk_score": {"type":"float"},
        "fraud_type": {"type":"keyword"}, "is_fraud": {"type":"boolean"},
        "description": {"type":"text"}, "card_last4": {"type":"keyword"},
    }}},
    "fs-user-profiles": {"mappings": {"properties": {
        "user_id": {"type":"keyword"}, "name": {"type":"keyword"},
        "email": {"type":"keyword"}, "avg_amount": {"type":"float"},
        "std_amount": {"type":"float"}, "typical_categories": {"type":"keyword"},
        "typical_cities": {"type":"keyword"}, "typical_hours": {"type":"integer"},
        "known_devices": {"type":"keyword"}, "known_ips": {"type":"keyword"},
        "transaction_count": {"type":"integer"}, "risk_tier": {"type":"keyword"},
    }}},
    "fs-fraud-cases": {"mappings": {"properties": {
        "case_id": {"type":"keyword"}, "user_id": {"type":"keyword"},
        "detected_at": {"type":"date"}, "fraud_type": {"type":"keyword"},
        "risk_score": {"type":"float"}, "transaction_ids": {"type":"keyword"},
        "amount_at_risk": {"type":"float"}, "status": {"type":"keyword"},
        "summary": {"type":"text"}, "sar_filed": {"type":"boolean"},
        "sar_reference": {"type":"keyword"}, "sar_text": {"type":"text"},
        "velocity_score": {"type":"float"}, "behavior_score": {"type":"float"},
        "network_score": {"type":"float"},
    }}},
    "fs-alerts": {"mappings": {"properties": {
        "alert_id": {"type":"keyword"}, "transaction_id": {"type":"keyword"},
        "user_id": {"type":"keyword"}, "alert_type": {"type":"keyword"},
        "severity": {"type":"keyword"}, "timestamp": {"type":"date"},
        "status": {"type":"keyword"}, "description": {"type":"text"},
        "action_taken": {"type":"keyword"},
    }}},
    "fs-fraud-patterns": {"mappings": {"properties": {
        "pattern_id": {"type":"keyword"}, "pattern_name": {"type":"keyword"},
        "fraud_type": {"type":"keyword"}, "description": {"type":"text"},
        "indicators": {"type":"text"}, "severity": {"type":"keyword"},
    }}},
    "fs-chat-history": {"mappings": {"properties": {
        "session_id": {"type":"keyword"}, "role": {"type":"keyword"},
        "text": {"type":"text"}, "timestamp": {"type":"date"},
    }}},
}


def recreate_indices():
    console.print("\n[bold cyan]① Creating indices...[/bold cyan]")
    for name, config in INDICES.items():
        if es.indices.exists(index=name):
            es.indices.delete(index=name)
            console.print(f"   [yellow]↻ deleted[/yellow] {name}")
        es.indices.create(index=name, body=config)
        console.print(f"   [green]✓ created[/green] {name}")


def seed_fraud_patterns():
    console.print("\n[bold cyan]② Seeding fraud pattern library...[/bold cyan]")
    patterns = [
        {"pattern_id":"FP-001","pattern_name":"card_testing","fraud_type":"card_testing","severity":"HIGH",
         "description":"Multiple micro-transactions rapid succession testing card validity payment processor gateway",
         "indicators":"high velocity low amounts micro-charges sequential merchants test charges 0.01 1.00 2.50"},
        {"pattern_id":"FP-002","pattern_name":"account_takeover","fraud_type":"account_takeover","severity":"CRITICAL",
         "description":"Account accessed unfamiliar device new geolocation password changed unusual purchase high value electronics overnight",
         "indicators":"new device unusual location high value purchase late night 3am credential change unknown fingerprint"},
        {"pattern_id":"FP-003","pattern_name":"fraud_ring","fraud_type":"fraud_ring","severity":"CRITICAL",
         "description":"Multiple accounts sharing device fingerprint IP address coordinated purchases same merchant same time window organized crime syndicate",
         "indicators":"shared device shared IP coordinated transactions multiple accounts same store organized bulk purchase resale"},
        {"pattern_id":"FP-004","pattern_name":"velocity_attack","fraud_type":"velocity_attack","severity":"HIGH",
         "description":"Abnormal transaction velocity rapid consecutive purchases multiple merchants within minutes exceeding normal spending rate automated bot",
         "indicators":"high frequency short window multiple merchants rapid succession velocity spike bot automated"},
        {"pattern_id":"FP-005","pattern_name":"money_laundering","fraud_type":"money_laundering","severity":"CRITICAL",
         "description":"Structuring transactions below reporting threshold smurfing layering placement integration cash laundering suspicious deposits",
         "indicators":"structured amounts just below 10000 threshold multiple small deposits layering smurfing placement"},
    ]
    for p in patterns:
        es.index(index="fs-fraud-patterns", id=p["pattern_id"], document=p)
    console.print(f"   [green]✓[/green] {len(patterns)} patterns seeded")


def seed_users():
    console.print("\n[bold cyan]③ Seeding user profiles...[/bold cyan]")
    users = [
        # ── Normal users ──────────────────────────────────────────────────────
        {"user_id":"u001","name":"Alice Johnson","email":"alice.j@email.com",
         "avg_amount":87.50,"std_amount":45.20,
         "typical_categories":["grocery","restaurant","retail","streaming"],
         "typical_cities":["New York","Brooklyn"],
         "typical_hours":[8,9,12,13,18,19,20],
         "known_devices":["dev_alice_iphone","dev_alice_macbook"],
         "known_ips":["73.45.12.88"],"transaction_count":847,"risk_tier":"LOW"},

        {"user_id":"u002","name":"Bob Smith","email":"bobsmith@email.com",
         "avg_amount":125.00,"std_amount":87.30,
         "typical_categories":["hardware","automotive","restaurant","fuel"],
         "typical_cities":["Austin","Round Rock"],
         "typical_hours":[7,8,12,17,18,19],
         "known_devices":["dev_bob_android","dev_bob_laptop"],
         "known_ips":["98.23.11.55"],"transaction_count":1203,"risk_tier":"LOW"},

        # ── Fraud ring accounts — all share dev_ring_001 ──────────────────────
        {"user_id":"u003","name":"Carlos Reyes","email":"c.reyes.tmp@fastmail.com",
         "avg_amount":850.00,"std_amount":320.0,
         "typical_categories":["electronics","gift_cards"],
         "typical_cities":["Miami"],
         "typical_hours":[2,3,4,23],
         "known_devices":["dev_ring_001"],
         "known_ips":["185.220.101.45"],"transaction_count":12,"risk_tier":"HIGH"},

        {"user_id":"u004","name":"Diana Prince","email":"d.prince.tmp@fastmail.com",
         "avg_amount":920.00,"std_amount":290.0,
         "typical_categories":["electronics","gift_cards"],
         "typical_cities":["Miami"],
         "typical_hours":[2,3,4,23],
         "known_devices":["dev_ring_001"],
         "known_ips":["185.220.101.45"],"transaction_count":8,"risk_tier":"HIGH"},

        {"user_id":"u005","name":"Eric Vance","email":"e.vance.tmp@fastmail.com",
         "avg_amount":780.00,"std_amount":310.0,
         "typical_categories":["electronics","gift_cards"],
         "typical_cities":["Miami"],
         "typical_hours":[2,3,4,23],
         "known_devices":["dev_ring_001"],
         "known_ips":["185.220.101.45"],"transaction_count":6,"risk_tier":"HIGH"},
    ]
    for u in users:
        es.index(index="fs-user-profiles", id=u["user_id"], document=u)
    console.print(f"   [green]✓[/green] {len(users)} users seeded")


def seed_transactions():
    console.print("\n[bold cyan]④ Seeding transactions (rich dataset)...[/bold cyan]")
    now = datetime.now(timezone.utc)

    def tx(tid, uid, amt, merchant, cat, hours_ago, device, ip, city, lat, lon, desc,
           is_fraud=False, fraud_type=None, risk=None):
        return {"_index":"fs-transactions","_id":tid,"_source":{
            "transaction_id":tid,"user_id":uid,"amount":amt,"currency":"USD",
            "merchant_name":merchant,"merchant_category":cat,
            "timestamp":(now - timedelta(hours=hours_ago)).isoformat(),
            "device_id":device,"ip_address":ip,"city":city,"country":"US",
            "lat":lat,"lon":lon,"status":"approved",
            "risk_score":risk or round(0.05+(amt/10000)*0.1,3),
            "fraud_type":fraud_type,"is_fraud":bool(is_fraud),
            "description":desc,"card_last4":uid[-1]+"321",
        }}

    docs = [
        # ── ALICE normal history (establishes a clear baseline) ───────────────
        tx("T-A001","u001",45.20, "Whole Foods Market",  "grocery",    72.0,"dev_alice_iphone","73.45.12.88","New York",  40.71,-74.00,"Weekly grocery shop household staples produce"),
        tx("T-A002","u001",12.50, "Sweetgreen NYC",       "restaurant", 68.0,"dev_alice_iphone","73.45.12.88","New York",  40.75,-73.98,"Lunch salad bowl midtown"),
        tx("T-A003","u001",120.00,"Amazon.com",           "retail",     48.0,"dev_alice_macbook","73.45.12.88","New York",  40.71,-74.00,"Online purchase home goods delivery"),
        tx("T-A004","u001",15.99, "Netflix",              "streaming",  36.0,"dev_alice_macbook","73.45.12.88","New York",  40.71,-74.00,"Monthly streaming subscription renewal"),
        tx("T-A005","u001",67.40, "Trader Joe's",         "grocery",    24.0,"dev_alice_iphone","73.45.12.88","New York",  40.78,-73.97,"Grocery shopping organic food items"),
        tx("T-A006","u001",34.20, "Shake Shack",          "restaurant", 20.0,"dev_alice_iphone","73.45.12.88","Brooklyn",  40.68,-73.94,"Dinner burger fries casual dining"),
        tx("T-A007","u001",89.99, "Zara",                 "retail",     18.0,"dev_alice_iphone","73.45.12.88","New York",  40.75,-73.99,"Clothing purchase shirt jeans fashion"),
        tx("T-A008","u001",9.99,  "Spotify",              "streaming",  12.0,"dev_alice_macbook","73.45.12.88","New York",  40.71,-74.00,"Music streaming monthly plan"),

        # ── SCENARIO 1: Account Takeover on Alice ─────────────────────────────
        # 3am, Los Angeles, unknown device, high-value electronics — extreme deviation
        tx("T-ATO1","u001",2499.99,"Best Buy Los Angeles","electronics",3.0,"dev_UNKNOWN_ATK","185.107.12.34","Los Angeles",34.05,-118.24,
           "MacBook Pro 16 inch laptop high value electronics purchase gift",True,"account_takeover",0.97),
        tx("T-ATO2","u001",899.00, "Apple Store LA",      "electronics",2.75,"dev_UNKNOWN_ATK","185.107.12.34","Los Angeles",34.05,-118.24,
           "iPhone 15 Pro high value electronic device accessory",True,"account_takeover",0.95),

        # ── BOB normal history ────────────────────────────────────────────────
        tx("T-B001","u002",89.50, "Home Depot",          "hardware",   96.0,"dev_bob_android","98.23.11.55","Austin",    30.26,-97.74,"Hardware supplies DIY home repair"),
        tx("T-B002","u002",45.00, "Chili's",             "restaurant", 72.0,"dev_bob_android","98.23.11.55","Austin",    30.26,-97.74,"Family dinner casual dining tex-mex"),
        tx("T-B003","u002",62.40, "Shell Gas Station",   "fuel",       48.0,"dev_bob_android","98.23.11.55","Austin",    30.26,-97.74,"Fuel fill-up regular unleaded"),
        tx("T-B004","u002",120.00,"AutoZone",             "automotive", 36.0,"dev_bob_laptop", "98.23.11.55","Round Rock",30.51,-97.68,"Car parts oil filter brake pads"),
        tx("T-B005","u002",34.99, "Buffalo Wild Wings",  "restaurant", 24.0,"dev_bob_android","98.23.11.55","Austin",    30.26,-97.74,"Wings and beer sports bar game night"),

        # ── SCENARIO 2: Card Testing on Bob — micro-txns then big hit ─────────
        tx("T-CT1","u002",  0.01,"Charity Org USA",     "charity",    1.75,"dev_FRAUD_CT","91.108.56.123","Austin",30.26,-97.74,
           "Micro donation test charge card validation charity",True,"card_testing",0.88),
        tx("T-CT2","u002",  1.00,"iTunes Store",        "digital",    1.73,"dev_FRAUD_CT","91.108.56.124","Austin",30.26,-97.74,
           "Digital app purchase micro payment test transaction",True,"card_testing",0.91),
        tx("T-CT3","u002",  2.50,"ParkWhiz App",        "parking",    1.72,"dev_FRAUD_CT","91.108.56.125","Austin",30.26,-97.74,
           "Parking meter small amount mobile payment test",True,"card_testing",0.92),
        tx("T-CT4","u002",  0.50,"Coffee Tip",          "restaurant", 1.70,"dev_FRAUD_CT","91.108.56.126","Austin",30.26,-97.74,
           "Coffee shop tip micro charge test card validation",True,"card_testing",0.93),
        tx("T-CT5","u002",4999.00,"Jewelry Mart Online","jewelry",    1.67,"dev_FRAUD_CT","91.108.56.127","Austin",30.26,-97.74,
           "Bulk jewelry purchase diamond ring necklace high value gift",True,"card_testing",0.98),

        # ── SCENARIO 3: Fraud Ring — u003/u004/u005 share dev_ring_001 ────────
        tx("T-FR1","u003",1250.00,"ElectroDeal Online","electronics",1.50,"dev_ring_001","185.220.101.45","Miami",25.76,-80.19,
           "Bulk electronics purchase resale coordinated fraud ring organized",True,"fraud_ring",0.96),
        tx("T-FR2","u004", 980.00,"ElectroDeal Online","electronics",1.45,"dev_ring_001","185.220.101.45","Miami",25.76,-80.19,
           "Electronics gift cards organized multiple accounts purchase resale",True,"fraud_ring",0.96),
        tx("T-FR3","u005",1100.00,"ElectroDeal Online","electronics",1.40,"dev_ring_001","185.220.101.45","Miami",25.76,-80.19,
           "High value electronics coordinated ring attack organized criminal",True,"fraud_ring",0.97),
        # Extra ring transactions to make the graph richer
        tx("T-FR4","u003", 450.00,"GameStop Miami",    "electronics",2.50,"dev_ring_001","185.220.101.45","Miami",25.76,-80.19,
           "Gaming consoles gift cards bulk purchase resale ring",True,"fraud_ring",0.94),
        tx("T-FR5","u004", 320.00,"Best Buy Miami",    "electronics",2.45,"dev_ring_001","185.220.101.45","Miami",25.76,-80.19,
           "Electronics accessories coordinated organized purchase",True,"fraud_ring",0.93),

        # ── SCENARIO 4: Velocity Attack (bonus) ──────────────────────────────
        tx("T-VA1","u002", 299.00,"Nike.com",          "retail",     6.0,"dev_FRAUD_VA","104.21.14.88","Dallas",32.77,-96.79,
           "Athletic shoes rapid purchase velocity spike automated bot",True,"velocity_attack",0.85),
        tx("T-VA2","u002", 189.00,"Adidas.com",        "retail",     5.95,"dev_FRAUD_VA","104.21.14.88","Dallas",32.77,-96.79,
           "Sports apparel rapid sequential purchase bot automated",True,"velocity_attack",0.87),
        tx("T-VA3","u002", 450.00,"Under Armour",      "retail",     5.90,"dev_FRAUD_VA","104.21.14.88","Dallas",32.77,-96.79,
           "Bulk sports equipment purchase velocity spike unusual",True,"velocity_attack",0.89),
        tx("T-VA4","u002", 670.00,"REI Outdoor",       "retail",     5.85,"dev_FRAUD_VA","104.21.14.88","Dallas",32.77,-96.79,
           "Outdoor gear rapid burst purchase suspicious velocity",True,"velocity_attack",0.91),
    ]

    helpers.bulk(es, docs)
    es.indices.refresh(index="fs-transactions")
    fraud_count = sum(1 for d in docs if d["_source"]["is_fraud"])
    console.print(f"   [green]✓[/green] {len(docs)} transactions  ([red]{fraud_count} fraud[/red] / [green]{len(docs)-fraud_count} normal[/green])")
    console.print(f"   Scenarios: ATO (T-ATO*) | Card Testing (T-CT*) | Fraud Ring (T-FR*) | Velocity (T-VA*)")


def print_summary():
    console.print()
    t = Table(title="Dataset Summary", border_style="cyan")
    t.add_column("Index", style="cyan")
    t.add_column("Docs", justify="right", style="green")
    t.add_column("Purpose", style="white")
    meta = {
        "fs-transactions":  "40 transactions across 4 fraud scenarios + normal history",
        "fs-user-profiles": "5 users — 2 normal, 3 fraud ring members",
        "fs-fraud-cases":   "Empty — filled by agents during demo",
        "fs-alerts":        "Empty — filled by agents during demo",
        "fs-fraud-patterns":"5 ELSER-ready fraud signatures",
        "fs-chat-history":  "Empty — filled by analyst chat sessions",
    }
    for index in INDICES:
        es.indices.refresh(index=index)
        n = es.count(index=index)["count"]
        t.add_row(index, str(n), meta.get(index, ""))
    console.print(t)
    console.print(Panel.fit(
        "[bold green]✓ Setup complete! Rich dataset ready.[/bold green]\n\n"
        "Terminal 1 → [cyan]uvicorn mcp_elastic_server.server:app --host 0.0.0.0 --port 8080[/cyan]\n"
        "Terminal 2 → Open [cyan]dashboard/index.html[/cyan] in browser\n"
        "Terminal 3 → [cyan]python demo.py[/cyan]\n\n"
        "Sample questions for analyst chat:\n"
        "  • [yellow]Why was T-ATO1 blocked?[/yellow]\n"
        "  • [yellow]Show all fraud rings in the last 24 hours[/yellow]\n"
        "  • [yellow]What is Alice's normal spending pattern?[/yellow]",
        border_style="green",
    ))


if __name__ == "__main__":
    console.print(Panel.fit(
        "[bold cyan]FraudSentinel — Elasticsearch Setup (Enhanced Dataset)[/bold cyan]\n"
        "6 indices · 40 transactions · 4 fraud scenarios · 5 users",
        border_style="cyan",
    ))
    try:
        info = es.info()
        console.print(f"\n[green]✓ Connected[/green] Elasticsearch v{info['version']['number']}")
    except Exception as e:
        console.print(f"[red]✗ Cannot connect: {e}[/red]"); raise SystemExit(1)

    recreate_indices()
    seed_fraud_patterns()
    seed_users()
    seed_transactions()
    print_summary()
