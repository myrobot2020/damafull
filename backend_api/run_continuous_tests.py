import subprocess
import sys
import time
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Import the tracking file updater
from run_remaining_epochs import update_tracking_file

def run_script(script_name, args=None):
    print(f"\n=========================================")
    print(f"RUNNING {script_name} {' '.join(args or [])}")
    print(f"=========================================")
    
    start_time = time.time()
    cmd = [sys.executable, script_name] + (args or [])
    res = subprocess.run(cmd, cwd=str(ROOT), capture_output=False)
    
    duration = time.time() - start_time
    print(f"\nCompleted in {duration:.1f}s")
    
    if res.returncode != 0:
        print(f"Error: {script_name} failed with return code {res.returncode}")
        return False
    return True

def handle_tracking_update(epoch, cycle):
    summary_path = ROOT / f"epoch_{epoch}_cycle_{cycle}_summary.json"
    if summary_path.is_file():
        try:
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            avg_score = float(summary.get("avg_score", 0.0))
            notes = "Iterative optimization. Maintained score tracking."
            update_tracking_file(str(epoch), str(cycle), avg_score, notes)
        except Exception as e:
            print(f"Error updating tracking file for Epoch {epoch} Cycle {cycle}: {e}")

def main():
    # 1. Run Single-Turn Regression Baseline (Epoch 1 Cycle 1)
    # This runs Q1-Q5 to make sure single-turn RAG is healthy
    success = run_script("epoch_evaluator.py", ["1", "1"])
    if not success:
        print("Stopping continuous integration due to single-turn regression baseline failure.")
        sys.exit(1)
        
    # 2. Run remaining Epoch 5 cycles (Cycle 4 and Cycle 5) to complete the 125 runs
    success = run_script("epoch_evaluator.py", ["5", "4"])
    if not success:
        print("Stopping continuous integration due to Epoch 5 Cycle 4 failure.")
        sys.exit(1)
    handle_tracking_update("5", "4")
        
    success = run_script("epoch_evaluator.py", ["5", "5"])
    if not success:
        print("Stopping continuous integration due to Epoch 5 Cycle 5 failure.")
        sys.exit(1)
    handle_tracking_update("5", "5")
        
    # 3. Run Conversational & Behavioral Evaluation Suite
    # This checks context switching, poisoning resistance, hallucination confidence,
    # semantic intent classification, retrieval stability, live tool calling, and Socratic engagement.
    success = run_script("behavioral_evaluator.py")
    if not success:
        print("Stopping continuous integration due to behavioral evaluation failure.")
        sys.exit(1)
        
    # 4. Run 100-Point Engagement & Conversational Quality Self-Evaluation
    success = run_script("evaluate_100_points.py")
    if not success:
        print("Stopping continuous integration due to 100-point self-evaluation failure.")
        sys.exit(1)
        
    print("\n🎉 ALL TESTS IN CONTINUOUS INTEGRATION PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    main()
