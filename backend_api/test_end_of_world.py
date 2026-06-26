import asyncio
import sys
from pathlib import Path

# Setup path to include 'lang'
ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT / "lang"))

from an1_app.models import QueryRequest
from an1_app.rag import run_rag
from sentence_transformers import SentenceTransformer

async def test_end_of_world():
    print("Loading model...")
    model = SentenceTransformer("all-MiniLM-L6-v2")

    req = QueryRequest(
        question="What did the Buddha say about the end of the world?",
        use_llm=True,
        book="all"
    )

    print(f"Running RAG for: {req.question}")
    chunks, answer = await run_rag(req, embed_model=model)

    print("\n=== RETRIEVED CHUNKS ===")
    for i, c in enumerate(chunks[:3]):
        print(f"[{i+1}] {c.suttaid} ({c.kind}): {c.text[:150]}...")

    print("\n=== AI ANSWER ===")
    print(answer)

if __name__ == "__main__":
    # Ensure DAMA_LLM is set to something that works in this environment
    # If the user has Ollama running, it will use that.
    asyncio.run(test_end_of_world())
