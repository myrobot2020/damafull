import asyncio
import sys
import os
from pathlib import Path

# Setup path
ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT / "lang"))

from an1_app.retrievers.router import retrieve_hybrid
from an1_app.rag import _chunks_for_llm_paired_by_suttaid, build_rich_prompt
from sentence_transformers import SentenceTransformer

async def run_eval(query):
    print(f"\n=== EVALUATING QUERY: {query} ===")
    model = SentenceTransformer("all-MiniLM-L6-v2")

    # 1. Retrieval
    chunks = await retrieve_hybrid(query, 5, embed_model=model)
    print(f"Retrieved {len(chunks)} chunks (including paired results)")

    # 2. Prep for LLM
    llm_chunks = _chunks_for_llm_paired_by_suttaid(chunks, max_n=10)

    # 3. Build Prompt
    system, user = build_rich_prompt(query, llm_chunks)

    # Verification
    print(f"IDs in Context: {[c.suttaid for c in llm_chunks]}")
    has_sutta = any(c.kind == 'sutta' for c in llm_chunks)
    has_comm = any(c.kind == 'commentary' for c in llm_chunks)
    print(f"Contains Sutta: {has_sutta}")
    print(f"Contains Commentary: {has_comm}")

    print("\n--- SAMPLE FORMATTED CHUNK ---")
    if llm_chunks:
        print(llm_chunks[0].text[:300] + "...")

async def main():
    queries = [
        "What are the disadvantages of not keeping precepts?",
        "What happens if someone reviles an Aryan?",
        "Why shouldn't a monk stay in one place too long?"
    ]
    for q in queries:
        await run_eval(q)

if __name__ == "__main__":
    asyncio.run(main())
