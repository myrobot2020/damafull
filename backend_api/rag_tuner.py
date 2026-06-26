import asyncio
import json
import itertools
import copy
import sys
import os
import time
import subprocess
from pathlib import Path

# Setup paths to include 'lang'
ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT / "lang"))

from an1_app.models import QueryRequest
from an1_app.rag import run_rag, load_rag_config
from an1_app.llm_clients.factory import get_llm_client
from sentence_transformers import SentenceTransformer

# Import cycles directly from generate_lance_report for shared truth
from generate_lance_report import CYCLES, ORIGINAL_QUESTIONS

CONFIG_PATH = Path("rag_config.json")
BEST_SCORE_PATH = Path("best_score.txt")

def save_config(cfg):
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

def get_best_score():
    if BEST_SCORE_PATH.is_file():
        try:
            return float(BEST_SCORE_PATH.read_text(encoding="utf-8").strip())
        except ValueError:
            return 0.0
    return 0.0

def score_with_llm(llm, question, answer, context_text):
    """LLM Judge Layer scoring faithfulness, relevance, and citation grounding from 0.0 to 1.0"""
    prompt = f"""You are a strict, medical/legal-grade QA evaluator of RAG systems.
Review the user's question, the AI-generated answer, and the retrieved context passages below:

Question: {question}
AI Answer: {answer}
Retrieved Context Passages:
{context_text}

---
Evaluate the AI Answer on three criteria:
1. FAITHFULNESS: Is every fact in the answer 100% supported by the retrieved context? (No speculation, no outside training bias).
2. ANSWER RELEVANCE: Does the answer address the question directly without moral generalities or narrative fluff?
3. CITATION GROUNDING: Are all (AN ...) and (cAN ...) citations correct and only referencing the allowed passages?

Based on these guidelines, output a single floating point score between 0.0 and 1.0 (where 1.0 is mathematically perfect grounding and 0.0 is complete hallucination).

Provide ONLY the float number in your response (e.g. "0.85"). Do not write any other explanation or words.
"""
    try:
        resp = llm([{"role": "user", "content": prompt}])
        # Extract the float from response
        match = re.search(r"(\d+(?:\.\d+)?)", resp)
        if match:
            score = float(match.group(1))
            return min(max(score, 0.0), 1.0)
    except Exception as e:
        print(f"  [LLM Judge Error]: {e}")
    return 0.0

# Bounded parameter manifold search space (avoiding heavy restarts)
SEARCH_SPACE = {
    "k": [2, 3, 4],
    "similarity_threshold": [0.75, 0.80, 0.85, 0.90],
    "lexical_boost_weight": [0.5, 1.0, 1.5],
    "prompt_variant": ["zero_trust_strict", "strict_extraction", "conversational_balanced"]
}

def generate_candidates(base_cfg):
    keys = list(SEARCH_SPACE.keys())
    values = [SEARCH_SPACE[k] for k in keys]
    
    for combo in itertools.product(*values):
        cfg = copy.deepcopy(base_cfg)
        params = dict(zip(keys, combo))
        
        cfg["retrieval"]["k"] = params["k"]
        cfg["retrieval"]["similarity_threshold"] = params["similarity_threshold"]
        cfg["retrieval"]["lexical_boost_weight"] = params["lexical_boost_weight"]
        cfg["generation"]["prompt_variant"] = params["prompt_variant"]
        
        yield cfg

async def evaluate_config(questions, model):
    """Runs evaluations sequentially (safe for local VRAM) and returns (score, results)"""
    llm = get_llm_client()
    total_score = 0.0
    results = []
    
    for i, (sid, q) in enumerate(questions):
        req = QueryRequest(question=q, use_llm=True, book="all")
        try:
            chunks, answer = await run_rag(req, embed_model=model)
            context_text = "\n\n".join(f"[SuttaID: {c.suttaid}] {c.text}" for c in chunks)
            
            # Score each query with our LLM Judge
            score = score_with_llm(llm, q, answer, context_text)
            total_score += score
            print(f"  [{i+1}/{len(questions)}] Sutta {sid} -> Judge Score: {score:.2f}")
            results.append((sid, q, answer, score))
        except Exception as e:
            print(f"  [{i+1}/{len(questions)}] Error on {sid}: {e}")
            results.append((sid, q, f"Error: {e}", 0.0))
            
    avg_score = total_score / len(questions) if questions else 0.0
    return avg_score, results

async def main():
    import re # Needed for float extraction in judge
    global re
    
    cycle_num = "5"
    if len(sys.argv) > 1:
        arg = sys.argv[1].lower()
        if arg.startswith("--cycle"):
            if len(sys.argv) > 2:
                cycle_num = sys.argv[2]
            else:
                cycle_num = arg.replace("--cycle", "")
                
    questions = CYCLES.get(cycle_num, CYCLES["5"])
    print(f"🚀 Initializing RAG Parameter Search over Cycle {cycle_num} ({len(questions)} queries)...")
    
    base_cfg = load_rag_config()
    best_score = get_best_score()
    print(f"📈 Current Best Score Ground: {best_score:.3f}")
    
    model = SentenceTransformer("all-MiniLM-L6-v2")
    candidates = list(generate_candidates(base_cfg))
    print(f"🧱 Bounded Manifold size: {len(candidates)} combinations.")
    
    for idx, candidate in enumerate(candidates):
        print(f"\n--- [Combination {idx+1}/{len(candidates)}] ---")
        p = candidate["retrieval"]
        g = candidate["generation"]
        print(f"  Params: k={p['k']}, thresh={p['similarity_threshold']}, boost={p['lexical_boost_weight']}, prompt={g['prompt_variant']}")
        
        # Save config dynamically (logic reads this on query)
        save_config(candidate)
        
        # Evaluate
        avg_score, results = await evaluate_config(questions, model)
        print(f"  📊 Average Combination Score: {avg_score:.3f}")
        
        # Guarded Acceptance: Must exceed best score by at least 5% (0.05 absolute)
        if avg_score >= best_score + 0.05:
            print(f"  🎉 SUCCESS! Score improved: {best_score:.3f} -> {avg_score:.3f} (+{(avg_score - best_score):.3f})")
            best_score = avg_score
            BEST_SCORE_PATH.write_text(f"{best_score:.3f}", encoding="utf-8")
            base_cfg = copy.deepcopy(candidate) # Upgrade baseline
            
            # Commit config change to git
            subprocess.run(["git", "add", "rag_config.json"])
            subprocess.run(["git", "commit", "-m", f"Auto-heal RAG config improvement (Score: {best_score:.3f})"])
        else:
            print(f"  ❌ REJECTED (No improvement or under-performing). Restoring baseline config.")
            save_config(base_cfg)
            
    print(f"\n🏁 Tuning Complete! Optimal configuration saved to rag_config.json. Final score: {best_score:.3f}")

if __name__ == "__main__":
    asyncio.run(main())
