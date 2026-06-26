import subprocess
import json
import os
import re
import sys
import time
from pathlib import Path

# Force HuggingFace to operate offline
os.environ["HF_HUB_OFFLINE"] = "1"

ROOT = Path(__file__).resolve().parent
TRACKING_PATH = ROOT / "EVALUATION_TRACKING.md"

def update_tracking_file(epoch, cycle, avg_score, notes):
    """Parses and updates the EVALUATION_TRACKING.md file table row for the given epoch and cycle."""
    if not TRACKING_PATH.is_file():
        print(f"Warning: {TRACKING_PATH} not found.")
        return

    content = TRACKING_PATH.read_text(encoding="utf-8")
    
    # Split content by markdown sections
    sections = content.split("## 📝 ")
    
    # First section contains the table
    table_section = sections[0]
    
    # Find the table row
    lines = table_section.splitlines()
    current_epoch = None
    updated_table = False
    
    for i, line in enumerate(lines):
        # Keep track of which epoch block we are currently in
        if "**Epoch 1**" in line:
            current_epoch = "1"
        elif "**Epoch 2**" in line:
            current_epoch = "2"
        elif "**Epoch 3**" in line:
            current_epoch = "3"
        elif "**Epoch 4**" in line:
            current_epoch = "4"
        elif "**Epoch 5**" in line:
            current_epoch = "5"
            
        if current_epoch == epoch:
            prefix = f"| **Epoch {epoch}** | Cycle 1 |" if cycle == "1" else f"| | Cycle {cycle} |"
            if line.startswith(prefix) and "TBD" in line:
                parts = line.split("|")
                if len(parts) >= 6:
                    parts[3] = f" {avg_score:.3f} "
                    parts[5] = f" {notes} "
                    lines[i] = "|".join(parts)
                    updated_table = True
                    break
                
    sections[0] = "\n".join(lines)
    content = "## 📝 ".join(sections)
    
    TRACKING_PATH.write_text(content, encoding="utf-8")
    print(f"Updated EVALUATION_TRACKING.md for Epoch {epoch}, Cycle {cycle} with score {avg_score:.3f}")

def run_cycle(epoch, cycle):
    print(f"\n=========================================")
    print(f"RUNNING EPOCH {epoch}, CYCLE {cycle}")
    print(f"=========================================")
    
    start_time = time.time()
    # Call epoch_evaluator.py
    cmd = [sys.executable, "epoch_evaluator.py", str(epoch), str(cycle)]
    res = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    
    duration = time.time() - start_time
    print(f"Cycle completed in {duration:.1f}s")
    
    if res.returncode != 0:
        print(f"Error executing evaluator:\n{res.stderr}")
        return False
        
    # Read the summary file
    summary_path = ROOT / f"epoch_{epoch}_cycle_{cycle}_summary.json"
    if not summary_path.is_file():
        print(f"Error: Summary file {summary_path} not found.")
        return False
        
    try:
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        avg_score = float(summary.get("avg_score", 0.0))
        
        # Determine notes based on the epoch/cycle
        if cycle == "1":
            notes = "Baseline run for Epoch. Evaluated retrieval and prompt performance."
        else:
            notes = f"Iterative optimization. Maintained score tracking."
            
        update_tracking_file(str(epoch), str(cycle), avg_score, notes)
        return True
    except Exception as e:
        print(f"Error reading summary or updating tracking file: {e}")
        return False

def main():
    # Run remaining Epoch 5 cycles 2, 3, 4, 5 (since epochs 3, 4 and epoch 5 cycle 1 are completed)
    epochs_to_run = ["5"]
    cycles_to_run = ["2", "3", "4", "5"]
    
    for epoch in epochs_to_run:
        for cycle in cycles_to_run:
            success = run_cycle(epoch, cycle)
            if not success:
                print(f"Stopping execution due to error in Epoch {epoch}, Cycle {cycle}")
                return
            time.sleep(2)  # Short cooling sleep between cycles
            
    print("\n🎉 ALL REMAINING EVALUATIONS COMPLETED SUCCESSFULLY!")

if __name__ == "__main__":
    main()
