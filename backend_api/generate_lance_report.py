import asyncio
import sys
import time
from pathlib import Path

# Setup path to include 'lang'
ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT / "lang"))

from an1_app.models import QueryRequest
from an1_app.rag import run_rag
from sentence_transformers import SentenceTransformer

ORIGINAL_QUESTIONS = [
    ("AN 20.1.95", "What did the Buddha tell the ascetic Vappa about the waning of ignorance and the flow of asavas?"),
    ("AN 4.20.194", "What is the 'men of the leopard's path' and how does it relate to the purification of moral conduct?"),
    ("AN 5.20.1210", "What are the five specific disadvantages for a monk who falls asleep without mindfulness?"),
    ("AN 5.22.211", "What five consequences should a monk expect if they abuse or revile an Aryan?"),
    ("AN 5.22.213", "How does failing in morals lead to a loss of wealth, according to this sutta?"),
    ("AN 5.23.223", "Why is staying too long in one place considered a disadvantage for a monk's practice?"),
    ("AN 5.23.226", "What are the dangers of a monk spending too much time in the company of families?"),
    ("AN 5.24.234", "How can a resident monk be of great service to their fellow residents?"),
    ("AN 5.24.235", "In what five ways can a monk show true compassion (pity) towards householders?"),
    ("AN 5.25.250", "What are the dangers of becoming too personally devoted to a single monk?"),
    ("AN 5.26.254", "What are the five forms of stinginess, and which one does the Buddha call the meanest?"),
    ("AN 7.7.65", "What is the metaphor of the celestial coral tree (Kovilara) and the rejoicing of the devas?"),
    ("AN 7.7.66", "What was Sariputta's reflection on who a monk should respect and rely upon?"),
    ("AN 7.7.67", "Why does a monk's wish to be free from asavas often fail if they don't apply themselves to practice?")
]

CYCLE_1_QUESTIONS = [
    ("AN 5.22.211", "What does the teacher's commentary say about lay persons who abuse or revile Aryans?"),
    ("AN 5.22.213", "Why does failing in moral conduct lead to a bad reputation for a person?"),
    ("AN 5.26.254", "What are the five forms of stinginess and which one does the Buddha call the meanest?"),
    ("AN 7.7.65", "What is the metaphor of the celestial coral tree Kovilara and the devas?"),
    ("AN 7.7.66", "What was Sariputta's reflection on who a monk should respect and rely upon?")
]

CYCLE_2_QUESTIONS = [
    ("AN 5.20.1210", "What specific five consequences should a monk expect if they fall asleep unmindfully?"),
    ("AN 5.23.223", "What five specific drawbacks are mentioned for a monk staying too long in one place?"),
    ("AN 5.23.226", "What are the dangers for a monk spending too much time in the company of families?"),
    ("AN 5.24.234", "How can a resident monk be of great service to fellow residents?"),
    ("AN 5.25.250", "What are the specific dangers of becoming too devoted to a single monk?")
]

CYCLE_3_QUESTIONS = [
    ("AN 20.1.95", "What did the Buddha explain to the ascetic Vappa regarding the waning of ignorance and the flow of painful asavas?"),
    ("AN 4.20.194", "What is the factor of exertion for the purification of moral conduct, and what is its relation to the leopard's path?"),
    ("AN 7.7.67", "Why does a monk's wish to be free from asavas fail if they do not apply themselves to practice?"),
    ("AN 5.22.211", "What five consequences should a monk expect if they abuse or revile an Aryan?"),
    ("AN 5.22.213", "How does failing in morals lead to a loss of wealth and a bad reputation?")
]

CYCLE_4_QUESTIONS = [
    ("AN 5.25.250", "Explain the five drawbacks of being devoted to a single monk, detailing the role of the teacher's commentary."),
    ("AN 5.26.254", "What are the five kinds of stinginess, and how does the teacher's commentary explain the meanest one?"),
    ("AN 7.7.65", "Explain the full metaphor of the celestial coral tree Kovilara and how the devas of different realms rejoice."),
    ("AN 7.7.66", "What seven qualities does Sariputta reflect on that a monk should respect and rely upon?"),
    ("AN 20.1.95", "What does the Buddha explain to Vappa about the stopping of actions that cause pain and how it prevents new asavas?")
]

CYCLE_5_QUESTIONS = [
    ("AN 5.20.1210", "What are the advantages of not keeping precepts according to other books like the Digha Nikaya?"),
    ("AN 5.22.211", "Compare the disadvantages of reviling Aryans with the disadvantages of wealth loss in the moral suttas."),
    ("AN 5.26.254", "What did the Buddha say about stinginess with tech-knowledge like coding?"),
    ("AN 7.7.67", "What are the modern psychological benefits of mindfulness?"),
    ("AN 20.1.95", "What did Sariputta say to Vappa about the Kovilara tree?")
]

# We will populate other cycles as we progress
CYCLES = {
    "1": CYCLE_1_QUESTIONS,
    "2": CYCLE_2_QUESTIONS,
    "3": CYCLE_3_QUESTIONS,
    "4": CYCLE_4_QUESTIONS,
    "5": CYCLE_5_QUESTIONS,
    "temp_2": ORIGINAL_QUESTIONS[:2]
}

async def main():
    mode = "original"
    if len(sys.argv) > 1:
        arg = sys.argv[1].lower()
        if arg.startswith("--cycle"):
            if len(sys.argv) > 2:
                mode = sys.argv[2]
            else:
                mode = arg.replace("--cycle", "")
        elif arg == "--all":
            mode = "all"

    questions = ORIGINAL_QUESTIONS
    report_filename = "DAMA_LANCE_REPORT.md"

    if mode in CYCLES:
        questions = CYCLES[mode]
        report_filename = f"DAMA_LANCE_REPORT_CYCLE_{mode}.md"
        print(f"Running Cycle {mode} with {len(questions)} custom questions...")
    elif mode == "all":
        questions = ORIGINAL_QUESTIONS + sum(CYCLES.values(), [])
        report_filename = "DAMA_LANCE_REPORT_ALL.md"
        print(f"Running ALL {len(questions)} evaluation questions...")
    else:
        print(f"Running original {len(questions)} questions...")

    print(f"Starting Knowledge Audit...")
    model = SentenceTransformer("all-MiniLM-L6-v2")

    report_path = Path(report_filename)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"# Dama Knowledge Audit: LanceDB (Cycle {mode})\n")
        f.write(f"Generated on: {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("This report evaluates the RAG performance of pipeline-generated suttas using the 'Gold Standard' logic.\n\n")

    for i, (sid, q) in enumerate(questions):
        print(f"[{i+1}/{len(questions)}] Querying {sid}...")
        start = time.time()

        req = QueryRequest(question=q, use_llm=True, book="all")
        try:
            chunks, answer = await run_rag(req, embed_model=model)
            latency = time.time() - start

            with open(report_path, "a", encoding="utf-8") as f:
                f.write(f"## {i+1}. {sid}\n")
                f.write(f"**Question:** {q}\n\n")
                f.write(f"**Sources Found:** {', '.join(set(c.suttaid for c in chunks))}\n\n")
                f.write(f"**AI Answer:**\n{answer}\n\n")
                f.write(f"--- (Latency: {latency:.2f}s) ---\n\n")
        except Exception as e:
            print(f"Error on {sid}: {e}")
            with open(report_path, "a", encoding="utf-8") as f:
                f.write(f"## {i+1}. {sid}\n**Error:** {str(e)}\n\n")

    print(f"\nAudit Complete! Report saved to: {report_path.absolute()}")

if __name__ == "__main__":
    asyncio.run(main())

