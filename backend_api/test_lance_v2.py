import asyncio
import sys
import os
from pathlib import Path

# Add 'lang' to path
ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT / "lang"))

from an1_app.retrievers.router import retrieve_hybrid
from sentence_transformers import SentenceTransformer

async def test():
    print("Loading model...")
    model = SentenceTransformer("all-MiniLM-L6-v2")
    print("Running query...")
    try:
        # Search for something known to be in the head of the DB (disadvantages)
        chunks = await retrieve_hybrid("disadvantages", 5, embed_model=model)
        print(f"Found {len(chunks)} chunks")
        for i, c in enumerate(chunks):
            print(f"\n--- Chunk {i+1} ---")
            print(f"Source: {c.source}")
            print(f"SuttaID: {c.suttaid}")
            print(f"Kind: {c.kind}")
            print(f"Text: {c.text[:200]}...")
    except Exception as e:
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test())
