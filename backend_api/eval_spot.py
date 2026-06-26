import asyncio
import sys
import time
from pathlib import Path

# Setup path
ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT / "lang"))

from an1_app.models import QueryRequest
from an1_app.rag import run_rag
from sentence_transformers import SentenceTransformer

async def main():
    # Ask a classic evaluation question
    question = "What five consequences should a monk expect if they abuse or revile an Aryan?"
    print(f"Running Spot Eval Query: \"{question}\"...\n")
    
    model = SentenceTransformer("all-MiniLM-L6-v2")
    start = time.time()
    
    req = QueryRequest(question=question, use_llm=True, book="all")
    try:
        chunks, answer = await run_rag(req, embed_model=model)
        latency = time.time() - start
        
        print(f"=== EVALUATION RESULTS ===")
        print(f"Latency: {latency:.2f} seconds")
        print(f"Sources Found in Context: {', '.join(set(c.suttaid for c in chunks))}")
        print(f"\n--- AI Answer ---")
        print(answer)
        print(f"==========================")
        
    except Exception as e:
        print(f"Error executing eval: {e}")

if __name__ == "__main__":
    asyncio.run(main())
