import json
import os
import time
from agent_prod import DiamondAnalyst, investigate # Uses the GPU-accelerated Cloud Agent

PROJECT_ID = "dama-492316"
OUTPUT_FILE = "master_forensic_ledger.json"

def generate_questions():
    """Generates 100 high-fidelity forensic questions for the Diamond Branch."""
    questions = []

    # Category 1: Integrity (Ghost Hunt)
    for i in range(1, 31):
        questions.append(f"Forensic Audit {i}: Cross-reference users vs user_events for day {i}. Identify any ID not in the registry and report their peak latency.")

    # Category 2: Stability (The Leak)
    for i in range(1, 31):
        questions.append(f"Stability Audit {i}: Calculate the latency delta between Day {i} and Day {i+1}. Does it match the hypothesized 10ms leak? Check agent_logs metadata for confirmation.")

    # Category 3: Reliability (Silent Crashes)
    for i in range(1, 21):
        questions.append(f"Reliability Audit {i}: Find all events in week {i%4 + 1} where confidence was > 0.90 but the metadata contains a 'traceback'. Explain the contradiction.")

    # Category 4: Statistical & Edge Cases
    for i in range(1, 21):
        questions.append(f"Edge Case {i}: If a user from the 'Diamond' tier (check registry first) has latency > 500ms on a Monday, calculate the cost of their retries. If no Diamond tier, explain the PRO impact.")

    return questions

def run_batch():
    print("💎 STARTING BATCH FORENSIC INOCULATION (100 QUESTIONS)")
    print("⚡ ACCELERATION: RTX 3050 ACTIVE")

    questions = generate_questions()
    ledger = []

    for idx, q in enumerate(questions):
        start_time = time.time()
        print(f"[{idx+1}/100] Querying: {q[:60]}...")

        try:
            # Call the agent's main reasoning loop
            result, trace = investigate(q)

            entry = {
                "id": idx + 1,
                "question": q,
                "answer": result.get("answer"),
                "thought": result.get("thought"),
                "confidence": result.get("confidence"),
                "latency_sec": round(time.time() - start_time, 2),
                "egg_detected": "Yes" if ("999" in str(result) or "leak" in str(result).lower() or "fault" in str(result).lower()) else "No"
            }
            ledger.append(entry)

            # Save progress every 10 queries
            if (idx + 1) % 10 == 0:
                with open(OUTPUT_FILE, "w") as f:
                    json.dump(ledger, f, indent=2)
                print(f"💾 Progress saved to {OUTPUT_FILE}")

        except Exception as e:
            print(f"❌ Error on query {idx+1}: {e}")

    print(f"✅ BATCH COMPLETE. 100 questions processed.")
    print(f"📄 Full Roadmap saved to: {OUTPUT_FILE}")

if __name__ == "__main__":
    run_batch()
