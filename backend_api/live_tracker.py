import os
from pathlib import Path

# Paths to update
PROJECT_ROOT = Path(r"C:\Users\ADMIN\Desktop\damachat")
ARTIFACT_DIR = Path(r"C:\Users\ADMIN\.gemini\antigravity\brain\3c8d3a5c-436e-4c24-a1b9-d5747c035eab")

PROGRESS_FILES = [
    PROJECT_ROOT / "live_progress.md",
    ARTIFACT_DIR / "live_progress.md"
]

def init_progress_file():
    os.makedirs(ARTIFACT_DIR, exist_ok=True)
    os.makedirs(PROJECT_ROOT, exist_ok=True)
    for progress_file in PROGRESS_FILES:
        with open(progress_file, "w", encoding="utf-8") as f:
            f.write("# 📊 Live Evaluation Progress Tracker\n\n")
            f.write("This table is updated in real-time as the RAG evaluation benchmark and multi-turn behavioral test suite run.\n\n")
            f.write("| Step | Test Case / Query | Status | Score | Latency | Details / Issues |\n")
            f.write("| :--- | :--- | :---: | :---: | :---: | :--- |\n")

def update_progress(step, query, status, score=None, latency=None, details=""):
    # Ensure all files exist
    for pf in PROGRESS_FILES:
        if not pf.is_file():
            init_progress_file()
            break
            
    # Read existing lines from the first file (they should be identical)
    try:
        lines = PROGRESS_FILES[0].read_text(encoding="utf-8").splitlines()
    except Exception:
        init_progress_file()
        lines = PROGRESS_FILES[0].read_text(encoding="utf-8").splitlines()
        
    updated = False
    new_lines = []
    
    score_str = f"{score:.2f}" if score is not None else "-"
    latency_str = f"{latency:.2f}s" if latency is not None else "-"
    
    # We escape any pipes in query/details to not break markdown table formatting
    query_clean = str(query).replace("|", "\\|")
    details_clean = str(details).replace("|", "\\|")
    
    new_row = f"| {step} | {query_clean} | {status} | {score_str} | {latency_str} | {details_clean} |"
    
    in_table = False
    for line in lines:
        if line.startswith("| Step |"):
            in_table = True
            new_lines.append(line)
            continue
        # If the row already exists for this step and query, update it
        if in_table and line.startswith(f"| {step} | {query_clean} |"):
            new_lines.append(new_row)
            updated = True
        else:
            new_lines.append(line)
            
    if not updated:
        new_lines.append(new_row)
        
    content = "\n".join(new_lines) + "\n"
    for pf in PROGRESS_FILES:
        try:
            pf.write_text(content, encoding="utf-8")
        except Exception:
            pass
