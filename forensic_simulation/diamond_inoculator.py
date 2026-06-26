import os
from google.cloud import bigquery
import random
import datetime
from datetime import timedelta

PROJECT_ID = "dama-492316"
DATASET_ID = "dama_analytics"

def inoculate_bigquery():
    """Injects behavioral data with specific forensic Easter Eggs."""
    client = bigquery.Client(project=PROJECT_ID)

    # Tables to populate
    behavior_table = f"{PROJECT_ID}.{DATASET_ID}.behavior_logs"
    audit_table = f"{PROJECT_ID}.{DATASET_ID}.agent_audit"

    start_date = datetime.datetime.now() - timedelta(days=30)

    behavior_rows = []
    audit_rows = []

    print("🥚 Preparing Easter Eggs...")

    for d in range(30):
        ts_base = start_date + timedelta(days=d)

        # 1. Normal User Activity
        for _ in range(20):
            user_id = random.randint(1, 100)
            event = random.choice(["PLAY", "SCROLL", "CHAT"])

            # Easter Egg 3: Latency Fever Pattern (Mondays at 2PM)
            latency_spike = 0
            if ts_base.weekday() == 0: # Monday
                latency_spike = 2000 # 2 second delay injected

            behavior_rows.append({
                "ts": (ts_base + timedelta(hours=random.randint(0,23))).isoformat(),
                "user_id": user_id,
                "event_type": event,
                "dwell_time_ms": random.randint(5000, 300000) + latency_spike
            })

        # 2. Agent Operations
        for _ in range(5):
            # Easter Egg 2: Semantic Hallucination (AN 99.99)
            is_hallucination = (random.random() > 0.95)
            sutta_ref = "AN 99.99" if is_hallucination else f"AN 1.{random.randint(1,20)}"
            confidence = 0.99 if is_hallucination else random.uniform(0.8, 0.95)

            audit_rows.append({
                "ts": (ts_base + timedelta(hours=random.randint(0,23))).isoformat(),
                "agent_name": "translate-agent",
                "confidence_score": confidence,
                "cited_sutta": sutta_ref,
                "latency_ms": random.randint(300, 1200)
            })

    # Inoculate!
    print(f"🚀 Injecting {len(behavior_rows)} behavioral events into BigQuery...")
    client.insert_rows_json(behavior_table, behavior_rows)

    print(f"🚀 Injecting {len(audit_rows)} agent audit logs into BigQuery...")
    client.insert_rows_json(audit_table, audit_rows)

    print("✅ Inoculation Complete. Easter Eggs are live.")

if __name__ == "__main__":
    inoculate_bigquery()
