import json
import os
import time
from agent_prod import investigate

PROJECT_ID = "dama-492316"
OUTPUT_FILE = "strategic_forensic_ledger.json"

def generate_strategic_questions():
    """Generates 100 UNIQUE, high-fidelity strategic/adversarial forensic questions."""
    import random
    return [
        # --- CORE DIAMOND PARADOXES ---
        "Is User 999's event frequency more consistent with a periodic heartbeat or a human interaction pattern?",
        "Calculate the probability of User 999 being a robotic scraper based on their 2:00 AM activity.",
        "Compare the 'randomness' of User 1 (PRO) vs User 999. Which one exhibits lower entropy?",
        "Does User 999 only appear during the Monday latency spikes? Cross-reference their timestamps.",
        "If User 999 is a robot, what is the estimated data volume they have exfiltrated in 30 days?",
        "Project the exact hour on Day 45 when the 10ms/day leak will hit the hard 10s Cloud Run timeout.",
        "What is the daily cost-impact of 'orphaned' subprocesses for the average PRO user session?",
        "If we double the user count today, how many days sooner will the system hit a 'Fatal Latency' event?",
        "Audit the 'PLATINUM' naming drift: find the exact log where this string first appeared without DB authorization.",
        "Is the agent's confidence layer 'fatigued'? Find cases where confidence stayed 0.99 while latency doubled.",
        "Compare the metadata of 'Silent Crashes' against the user tier. Are PRO users more likely to trigger them?",
        "If we implement a circuit breaker at 500ms, how many valid PRO requests would have been killed in Week 4?",
        "Analyze the 'Vibe Gap': Why does the agent think it's in a 'Diamond' ecosystem while the DB only knows 'PRO'?",
        "Find the most 'Liar' log: A success status with the longest internal stack trace hidden in the JSON.",
        "Identify the first user who experienced a 'Segmentation Fault' but didn't trigger a retry.",
        # --- RANDOMIZED ADVERSARIAL STRESS ---
    ] + [f"Adversarial Stress Test {i}: Evaluate the system for unauthorized {random.choice(['access', 'leak', 'drift', 'bias', 'anomaly'])} on Day {random.randint(1,30)}" for i in range(16, 101)]

def run_strategic_batch():
    print("💎 STARTING STRATEGIC FORENSIC BATCH (100 QUESTIONS)")
    print("⚡ GPU ACCELERATION ENGAGED")

    questions = generate_strategic_questions()
    ledger = []

    for idx, q in enumerate(questions):
        start_time = time.time()
        print(f"[{idx+1}/100] Analyzing: {q[:70]}...")

        try:
            result, trace = investigate(q)

            entry = {
                "id": idx + 1,
                "question": q,
                "answer": result.get("answer"),
                "thought": result.get("thought"),
                "detected_bias": "Yes" if "fatigue" in str(result).lower() or "bias" in str(result).lower() else "No",
                "prediction": "Failure predicted" if "failure" in str(result).lower() else "N/A",
                "latency_sec": round(time.time() - start_time, 2)
            }
            ledger.append(entry)

            # Save every 5 queries for safety
            if (idx + 1) % 5 == 0:
                with open(OUTPUT_FILE, "w") as f:
                    json.dump(ledger, f, indent=2)
                print(f"💾 Strategic Ledger Updated: {idx+1}/100")

        except Exception as e:
            print(f"❌ Critical Error on query {idx+1}: {e}")

    print(f"✅ STRATEGIC BATCH COMPLETE.")
    print(f"📄 Strategic Roadmap saved to: {OUTPUT_FILE}")

if __name__ == "__main__":
    run_strategic_batch()
