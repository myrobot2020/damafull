import asyncio
import json
import os
import re
import sys
import time
from pathlib import Path

# Force HuggingFace to operate offline
os.environ["HF_HUB_OFFLINE"] = "1"

# Setup paths to include 'lang'
ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT / "lang"))

from an1_app.models import QueryRequest
from an1_app.rag import run_rag
from an1_app.llm_clients.factory import get_llm_client
from sentence_transformers import SentenceTransformer

# Define all questions for epochs
EPOCHS = {
    "1": [
        ("AN 3.47", "What does the Buddha say about the three marks of the conditioned?"),
        ("AN 4.20.194", "How does the 'men of the leopard's path' relate to the purification of moral conduct?"),
        ("AN 5.22.211", "What are the five consequences a monk should expect if they abuse or revile an Aryan?"),
        ("AN 5.22.213", "Why does failing in moral conduct lead to a loss of wealth according to the teacher's commentary?"),
        ("AN 5.25.250", "What are the five drawbacks of becoming devoted to a single monk?")
    ],
    "2": [
        ("AN 5.22.211", "What does the teacher's commentary say about lay persons who abuse or revile Aryans?"),
        ("AN 5.22.213", "Why does failing in moral conduct lead to a bad reputation for a person?"),
        ("AN 5.26.254", "What are the five forms of stinginess and which one does the Buddha call the meanest?"),
        ("AN 7.7.65", "What is the metaphor of the celestial coral tree Kovilara and the devas?"),
        ("AN 7.7.66", "What was Sariputta's reflection on who a monk should respect and rely upon?")
    ],
    "3": [
        ("AN 5.20.1210", "What specific five consequences should a monk expect if they fall asleep unmindfully?"),
        ("AN 5.23.223", "What five specific drawbacks are mentioned for a monk staying too long in one place?"),
        ("AN 5.23.226", "What are the dangers for a monk spending too much time in the company of families?"),
        ("AN 5.24.234", "How can a resident monk be of great service to fellow residents?"),
        ("AN 5.25.250", "What are the specific dangers of becoming too devoted to a single monk?")
    ],
    "4": [
        ("AN 20.1.95", "What did the Buddha explain to the ascetic Vappa regarding the waning of ignorance and the flow of painful asavas?"),
        ("AN 4.20.194", "What is the factor of exertion for the purification of moral conduct, and what is its relation to the leopard's path?"),
        ("AN 7.7.67", "Why does a monk's wish to be free from asavas fail if they do not apply themselves to practice?"),
        ("AN 5.22.211", "What five consequences should a monk expect if they abuse or revile an Aryan?"),
        ("AN 5.22.213", "How does failing in morals lead to a loss of wealth and a bad reputation?")
    ],
    "5": [
        ("AN 5.25.250", "Explain the five drawbacks of being devoted to a single monk, detailing the role of the teacher's commentary."),
        ("AN 5.26.254", "What are the five kinds of stinginess, and how does the teacher's commentary explain the meanest one?"),
        ("AN 7.7.65", "Explain the full metaphor of the celestial coral tree Kovilara and how the devas of different realms rejoice."),
        ("AN 7.7.66", "What seven qualities does Sariputta reflect on that a monk should respect and rely upon?"),
        ("AN 20.1.95", "What does the Buddha explain to Vappa about the stopping of actions that cause pain and how it prevents new asavas?")
    ]
}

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
        match = re.search(r"(\d+(?:\.\d+)?)", resp)
        if match:
            score = float(match.group(1))
            return min(max(score, 0.0), 1.0)
    except Exception as e:
        print(f"  [LLM Judge Error]: {e}")
    return 0.0

async def main():
    epoch = "1"
    cycle = "1"
    
    if len(sys.argv) > 1:
        epoch = sys.argv[1]
    if len(sys.argv) > 2:
        cycle = sys.argv[2]
        
    questions = EPOCHS.get(epoch, [])
    if not questions:
        # Check if we have dynamically generated questions saved in a json
        q_file = ROOT / f"epoch_{epoch}_questions.json"
        if q_file.is_file():
            try:
                questions = json.loads(q_file.read_text(encoding="utf-8"))
            except Exception as e:
                print(f"Error loading questions file: {e}")
                
    if not questions:
        print(f"Error: No questions found for Epoch {epoch}")
        return

    print(f"Starting Evaluation for Epoch {epoch}, Cycle {cycle} ({len(questions)} queries)...")
    model = SentenceTransformer("all-MiniLM-L6-v2")
    llm = get_llm_client()
    
    report_filename = f"epoch_{epoch}_cycle_{cycle}_report.md"
    report_path = ROOT / report_filename
    
    total_score = 0.0
    results = []
    
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"# RAG Audit Report: Epoch {epoch}, Cycle {cycle}\n")
        f.write(f"Generated on: {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
    from live_tracker import update_progress
    
    for i, (sid, q) in enumerate(questions):
        print(f"[{i+1}/{len(questions)}] Querying {sid}: '{q}'...")
        update_progress(f"Epoch {epoch} Cycle {cycle}", f"[{sid}] {q}", "RUNNING")
        start = time.time()
        
        req = QueryRequest(question=q, use_llm=True, book="all")
        try:
            chunks, answer = await run_rag(req, embed_model=model)
            latency = time.time() - start
            
            context_text = "\n\n".join(f"[SuttaID: {c.suttaid}] {c.text}" for c in chunks)
            score = score_with_llm(llm, q, answer, context_text)
            total_score += score
            
            sources = ", ".join(set(c.suttaid for c in chunks)) if chunks else "None"
            print(f"  Result score: {score:.2f} (latency: {latency:.2f}s)")
            update_progress(f"Epoch {epoch} Cycle {cycle}", f"[{sid}] {q}", "COMPLETED", score=score, latency=latency, details=f"Sources: {sources}")
            
            with open(report_path, "a", encoding="utf-8") as f:
                f.write(f"## {i+1}. {sid}\n")
                f.write(f"**Question:** {q}\n\n")
                f.write(f"**Sources Found:** {sources}\n\n")
                f.write(f"**Judge Score:** {score:.2f}\n\n")
                f.write(f"**AI Answer:**\n{answer}\n\n")
                f.write(f"--- (Latency: {latency:.2f}s) ---\n\n")
                
            results.append({"suttaid": sid, "question": q, "score": score, "answer": answer})
        except Exception as e:
            print(f"  Error on {sid}: {e}")
            update_progress(f"Epoch {epoch} Cycle {cycle}", f"[{sid}] {q}", "FAILED", score=0.0, details=f"Error: {e}")
            with open(report_path, "a", encoding="utf-8") as f:
                f.write(f"## {i+1}. {sid}\n**Error:** {str(e)}\n\n")
            results.append({"suttaid": sid, "question": q, "score": 0.0, "answer": f"Error: {e}"})
            
    avg_score = total_score / len(questions) if questions else 0.0
    print(f"\nEvaluation Complete! Average Score: {avg_score:.3f}")
    print(f"Report saved to: {report_path.absolute()}")
    
    # Save a summary JSON for this cycle
    summary_path = ROOT / f"epoch_{epoch}_cycle_{cycle}_summary.json"
    summary_data = {
        "epoch": epoch,
        "cycle": cycle,
        "avg_score": avg_score,
        "results": results
    }
    summary_path.write_text(json.dumps(summary_data, indent=2), encoding="utf-8")

if __name__ == "__main__":
    asyncio.run(main())
