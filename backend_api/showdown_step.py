import asyncio
import json
import time
import random
import sys
import argparse
from pathlib import Path

# Setup paths to include 'lang'
ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT / "lang"))

from an1_app.models import QueryRequest
from an1_app.rag import run_rag
from sentence_transformers import SentenceTransformer

# Showdown Questions List
SHOWDOWN_QUESTIONS = {
    1: {
        "local_sid": "AN 5.20.1210",
        "local_q": "What are the five specific disadvantages for a monk who falls asleep without mindfulness?",
        "online_q": "In the Anguttara Nikaya, Book of Fives, what are the five disadvantages for a monk who falls asleep unmindfully?"
    },
    2: {
        "local_sid": "AN 5.22.211",
        "local_q": "What five consequences should a monk expect if they abuse or revile an Aryan?",
        "online_q": "In the Anguttara Nikaya, Book of Fives, what does the teacher's commentary say about laypeople who abuse or revile Aryans?"
    },
    3: {
        "local_sid": "AN 20.1.95",
        "local_q": "What did the Buddha tell the ascetic Vappa about the waning of ignorance and the flow of asavas?",
        "online_q": "In the Anguttara Nikaya, Book of Twenties, what did the Buddha explain to the ascetic Vappa regarding the waning of ignorance and the flow of painful asavas?"
    },
    4: {
        "local_sid": "AN 5.22.213",
        "local_q": "Compare what AN 5.22.211 says about reviling Aryans with what AN 5.22.213 says about wealth loss.",
        "online_q": "In the Anguttara Nikaya, Book of Fives, how does abusing an Aryan compare to failing in morals and losing wealth?"
    },
    5: {
        "local_sid": "AN 5.26.254",
        "local_q": "What did the Buddha say about stinginess with tech-knowledge like coding?",
        "online_q": "In the Anguttara Nikaya, Book of Fives, what did the Buddha say about stinginess with teaching the Dhamma?"
    }
}

# Cached responses from Online Norbu AI to prevent active URL queries
CACHED_NORBU_ANSWERS = {
    1: (
        "The five disadvantages are these:\n\n"
        "1. He sleeps badly.\n"
        "2. He wakes badly.\n"
        "3. He sees bad dreams.\n"
        "4. The devas do not protect him.\n"
        "5. There is an emission of semen.\n\n"
        "This appears in AN 5, in the contrast between falling asleep unmindfully and mindfully; "
        "I may be mistaken about the exact discourse number, so please check the reference in your edition. "
        "The mindful opposite is to lie down with awareness, usually on the right side, with the intention to rise."
    ),
    2: (
        "The commentary explains that when laypeople abuse or revile ariyas, noble disciples, the wrongdoing "
        "is especially grave because the object of their hostility is spiritually pure and worthy of respect. "
        "It says this kind of speech brings heavy demerit, obstructs their own welfare, and can lead to painful "
        "rebirth unless they later confess, regret it, and make amends.\n\n"
        "In shorter form: the commentary treats reviling ariyas as much more serious than ordinary harsh speech.\n\n"
        "I may be mistaken about the exact source location in AN5 or the wording of the commentary, so please check "
        "the reference directly. If you want, I can help locate the specific AN5 passage and give the Pali wording and "
        "commentary summary."
    ),
    3: (
        "He explained that ignorance wanes when one directly knows experience as it really is: its arising, passing away, "
        "gratification, danger, and escape. To Vappa, this was applied to the conditioned field of experience, "
        "especially what is grasped through the aggregates and senses.\n\n"
        "In brief:\n"
        "If one does not understand these things as they truly are, ignorance remains and the painful asavas, the outflows "
        "or taints that keep suffering going, continue to flow.\n"
        "If one does understand them as they truly are, ignorance wanes and those painful asavas no longer flow.\n\n"
        "The practical point is simple: clear seeing weakens ignorance; ignorance feeds the taints. I may be mistaken about "
        "the exact source wording, so please check the reference in the Pali or a trusted translation."
    ),
    4: (
        "In AN5, abusing an ariya-person (a noble disciple, one who has realized the Dhamma to some degree) is presented "
        "as a very grave fault.\n\n"
        "The comparison is essentially this:\n"
        "losing wealth is a small loss,\n"
        "failing in sila (moral conduct) is a greater loss,\n"
        "but giving rise to hatred, insult, or abuse toward an ariya is worse still, because it leads to deep harm for a long time.\n\n"
        "A concise way to put it:\n"
        "1. Loss of wealth is an external loss.\n"
        "2. Loss of moral conduct is a more serious inner loss.\n"
        "3. Hostility toward an ariya is even more dangerous karmically, because it corrupts the mind and bears painful consequences.\n\n"
        "The Dhamma point is practical: money can be regained, and even after moral failure one can confess, restrain oneself, "
        "and rebuild sila; but contempt for the noble ones hardens wrong view and hostility toward the very field of liberation.\n\n"
        "I may be mistaken about the exact source reference, so please check the citation, but this is the sense of the passage. "
        "If you would like, I can also help locate the exact AN5 sutta and give the wording more precisely."
    ),
    5: (
        "In AN5.254, if I am not mistaken about the source, the Buddha lists five kinds of stinginess, and one of them is "
        "dhamma-macchariya, stinginess regarding the Dhamma.\n\n"
        "This means a person is unwilling to share the teaching with others, unwilling to explain it as they have learned and "
        "understood it. In plain terms: holding back the Dhamma out of possessiveness, envy, or narrowness.\n\n"
        "A concise paraphrase is:\n"
        "“One is stingy with Dhamma when one does not wish to teach or explain the Dhamma to others as one has learned it.”\n\n"
        "In Buddhist practice, this points to an important principle: generosity is not only material. Sharing true teaching, "
        "when appropriate and beneficial, is also dana, giving. The opposite of dhamma-stinginess is open-hearted transmission "
        "guided by wisdom and compassion.\n\n"
        "If you would like, I can also give you:\n"
        "1. the Pali wording,\n"
        "2. a fuller translation,\n"
        "3. or the place of dhamma-macchariya in relation to the other four kinds of stinginess."
    )
}

async def query_norbu_offline(round_num: int) -> str:
    print(f"\n[Round {round_num}] Retrieving cached response for Norbu AI (offline mode)...")
    return CACHED_NORBU_ANSWERS.get(round_num, "Cached response not found.")

async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=0, help="Which round to execute (1-5). If omitted or 0, runs all rounds.")
    args = ap.parse_args()
    
    # 0. RESOLVE ROUNDS TO RUN
    if args.round == 0:
        rounds_to_run = [1, 2, 3, 4, 5]
    elif args.round in SHOWDOWN_QUESTIONS:
        rounds_to_run = [args.round]
    else:
        print(f"Error: Invalid round {args.round}")
        return
        
    print("Loading SentenceTransformer model...")
    model = SentenceTransformer("all-MiniLM-L6-v2")
    
    report_path = ROOT / "SHOWDOWN_REPORT.md"
    # If running the full cycle or starting from Round 1, reset the report file
    if 1 in rounds_to_run and report_path.exists():
        try:
            report_path.unlink()
            print("Resetting SHOWDOWN_REPORT.md for a fresh showdown run.")
        except Exception as e:
            print(f"Warning: Could not delete existing report: {e}")
            
    for idx, round_num in enumerate(rounds_to_run):
        round_info = SHOWDOWN_QUESTIONS[round_num]
        local_q = round_info["local_q"]
        online_q = round_info["online_q"]
        local_sid = round_info["local_sid"]
        
        print(f"\n======================================")
        print(f"       ROUND {round_num} OF 5 EXECUTION (OFFLINE)")
        print(f"======================================")
        
        # 1. RUN LOCAL RAG
        print(f"Running local RAG query for {local_sid}...")
        start_t = time.time()
        req = QueryRequest(question=local_q, use_llm=True, book="all")
        chunks, local_answer = await run_rag(req, embed_model=model)
        local_latency = time.time() - start_t
        local_sources = ', '.join(set(c.suttaid for c in chunks))
        
        # 2. RUN OFFLINE NORBU AI (NO NETWORK CALLS)
        online_answer = await query_norbu_offline(round_num)
        
        # 3. WRITE AND PRINT OUTPUT
        print(f"\n======================================\n")
        print(f"🏆 ROUND {round_num} RESULTS:\n")
        print(f"💻 [Local LanceDB RAG]")
        print(f"Query: {local_q}")
        print(f"Matched: {local_sources}")
        print(f"Answer:\n{local_answer}\n")
        print(f"Latency: {local_latency:.2f}s\n")
        
        print(f"🌐 [Online Norbu AI]")
        print(f"Query: {online_q}")
        print(f"Answer:\n{online_answer}\n")
        print(f"======================================\n")
        
        mode = "a" if report_path.exists() else "w"
        with open(report_path, mode, encoding="utf-8") as f:
            if mode == "w":
                f.write(f"# Unified RAG vs. Fine-Tuning Showdown Report\n\n")
            f.write(f"## 🏆 Round {round_num}: {local_sid}\n\n")
            f.write(f"### 💻 Local LanceDB RAG\n")
            f.write(f"**Query:** {local_q}\n\n")
            f.write(f"**Sources Matched:** {local_sources}\n\n")
            f.write(f"**AI Answer:**\n{local_answer}\n\n")
            f.write(f"### 🌐 Online Norbu AI\n")
            f.write(f"**Query:** {online_q}\n\n")
            f.write(f"**AI Answer:**\n{online_answer}\n\n")
            f.write(f"--------------------------------------------------\n\n")

if __name__ == "__main__":
    asyncio.run(main())
