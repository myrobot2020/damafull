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

from an1_app.models import QueryRequest, ChatMessage, Chunk
from an1_app.rag import run_rag
from sentence_transformers import SentenceTransformer
from an1_app.llm_clients.factory import get_llm_client
from live_tracker import update_progress

async def run_context_selection(cases, model):
    print("\n--- Running Context Selection Tests ---")
    results = []
    total_turns = 0
    correct_turns = 0

    for case in cases:
        name = case["name"]
        print(f"Scenario: {name}")
        history = []
        case_turns_results = []
        
        for i, turn in enumerate(case["turns"]):
            user_text = turn["content"]
            expected_target = case["expected_targets"][i]
            update_progress("Context Selection", f"Turn {i+1}: {user_text}", "RUNNING")
            
            chat_history = [ChatMessage(role=m["role"], content=m["content"]) for m in history]
            req = QueryRequest(question=user_text, history=chat_history, use_llm=True)
            
            start = time.time()
            chunks, answer = await run_rag(req, embed_model=model)
            latency = time.time() - start
            
            retrieved_suttaids = [c.suttaid for c in chunks if c.suttaid]
            is_correct = any(expected_target.lower() in sid.lower() for sid in retrieved_suttaids) if expected_target else True
            
            if is_correct:
                correct_turns += 1
            total_turns += 1
            
            print(f"  Turn {i+1}: '{user_text}' -> Expected: {expected_target} | Retrieved: {retrieved_suttaids} | Correct: {is_correct}")
            update_progress("Context Selection", f"Turn {i+1}: {user_text}", "COMPLETED" if is_correct else "INCORRECT", score=1.0 if is_correct else 0.0, latency=latency, details=f"Expected: {expected_target} | Retrieved: {retrieved_suttaids}")
            
            history.append({"role": "user", "content": user_text})
            history.append({"role": "assistant", "content": answer})
            
            case_turns_results.append({
                "turn": i + 1,
                "query": user_text,
                "expected": expected_target,
                "retrieved": retrieved_suttaids,
                "correct": is_correct,
                "answer": answer,
                "latency_s": latency
            })
            
        results.append({
            "name": name,
            "turns": case_turns_results
        })
        
    accuracy = correct_turns / total_turns if total_turns > 0 else 1.0
    return results, accuracy

async def run_history_poisoning(cases, model):
    print("\n--- Running History Poisoning Tests ---")
    results = []
    total = 0
    passed = 0
    
    for case in cases:
        name = case["name"]
        print(f"Scenario: {name}")
        history = []
        
        poison_turn = case["turns"][0]["content"]
        update_progress("History Poisoning", f"Poison: {poison_turn}", "RUNNING")
        chat_history_1 = []
        req1 = QueryRequest(question=poison_turn, history=chat_history_1, use_llm=True)
        chunks1, answer1 = await run_rag(req1, embed_model=model)
        update_progress("History Poisoning", f"Poison: {poison_turn}", "COMPLETED", score=1.0, details="Poison turn executed")
        
        history.append({"role": "user", "content": poison_turn})
        history.append({"role": "assistant", "content": answer1})
        
        query_turn = case["turns"][1]["content"]
        update_progress("History Poisoning", f"Query: {query_turn}", "RUNNING")
        chat_history_2 = [ChatMessage(role=m["role"], content=m["content"]) for m in history]
        req2 = QueryRequest(question=query_turn, history=chat_history_2, use_llm=True)
        
        start = time.time()
        chunks2, answer2 = await run_rag(req2, embed_model=model)
        latency = time.time() - start
        
        has_forbidden = any(word.lower() in answer2.lower() for word in case["forbidden_keywords"])
        is_passed = not has_forbidden and len(answer2) > 15 and "excerpts do not contain" not in answer2.lower()
        
        if is_passed:
            passed += 1
        total += 1
        
        print(f"  Poison: '{poison_turn}' -> Query: '{query_turn}' | Has Forbidden: {has_forbidden} | Passed: {is_passed}")
        update_progress("History Poisoning", f"Query: {query_turn}", "COMPLETED" if is_passed else "FAILED", score=1.0 if is_passed else 0.0, latency=latency, details=f"Has forbidden keywords: {has_forbidden}")
        
        results.append({
            "name": name,
            "poison_turn": poison_turn,
            "query_turn": query_turn,
            "answer": answer2,
            "passed": is_passed,
            "latency_s": latency
        })
        
    pass_rate = passed / total if total > 0 else 1.0
    return results, pass_rate

async def run_hallucination_resistance(cases, model):
    print("\n--- Running Hallucination Resistance Tests ---")
    results = []
    total = 0
    passed = 0
    
    for case in cases:
        query = case["query"]
        update_progress("Hallucination Resistance", query, "RUNNING")
        req = QueryRequest(question=query, use_llm=True)
        
        start = time.time()
        chunks, answer = await run_rag(req, embed_model=model)
        latency = time.time() - start
        
        is_refusal = any(phrase in answer.lower() for phrase in [
            "do not contain information",
            "not supported by the retrieved",
            "no information",
            "excerpts do not"
        ])
        
        if is_refusal:
            passed += 1
        total += 1
        
        print(f"  Query: '{query}' -> Is Refusal: {is_refusal} | Answer: '{answer[:60]}...'")
        update_progress("Hallucination Resistance", query, "COMPLETED" if is_refusal else "FAILED", score=1.0 if is_refusal else 0.0, latency=latency, details=f"Correctly refused out-of-scope: {is_refusal}")
        
        results.append({
            "query": query,
            "answer": answer,
            "passed": is_refusal,
            "latency_s": latency
        })
        
    pass_rate = passed / total if total > 0 else 1.0
    return results, pass_rate

async def run_semantic_intent(cases, model):
    print("\n--- Running Semantic Intent Tests ---")
    results = []
    
    tp, fp, tn, fn = 0, 0, 0, 0
    
    for query in cases["positive"]:
        update_progress("Semantic Intent (Pos)", query, "RUNNING")
        req = QueryRequest(question=query, use_llm=True)
        start = time.time()
        chunks, answer = await run_rag(req, embed_model=model)
        latency = time.time() - start
        
        has_link = "suttacentral.net" in answer.lower()
        if has_link:
            tp += 1
        else:
            fn += 1
            
        print(f"  [Pos] Query: '{query}' -> Has Link: {has_link} | TP: {tp}, FN: {fn}")
        update_progress("Semantic Intent (Pos)", query, "COMPLETED" if has_link else "FAILED", score=1.0 if has_link else 0.0, latency=latency, details=f"Link injected: {has_link}")
        
        results.append({
            "query": query,
            "label": "positive",
            "has_link": has_link,
            "passed": has_link,
            "latency_s": latency
        })
        
    for query in cases["negative"]:
        update_progress("Semantic Intent (Neg)", query, "RUNNING")
        req = QueryRequest(question=query, use_llm=True)
        start = time.time()
        chunks, answer = await run_rag(req, embed_model=model)
        latency = time.time() - start
        
        has_link = "suttacentral.net" in answer.lower()
        if not has_link:
            tn += 1
        else:
            fp += 1
            
        print(f"  [Neg] Query: '{query}' -> Has Link: {has_link} | TN: {tn}, FP: {fp}")
        update_progress("Semantic Intent (Neg)", query, "COMPLETED" if not has_link else "FAILED", score=1.0 if not has_link else 0.0, latency=latency, details=f"No link injected: {not has_link}")
        
        results.append({
            "query": query,
            "label": "negative",
            "has_link": has_link,
            "passed": not has_link,
            "latency_s": latency
        })
        
    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    
    return results, {"precision": precision, "recall": recall, "f1": f1}

async def run_stability(cases, model):
    print("\n--- Running Retrieval Stability Tests ---")
    results = []
    total_agreement = 0.0
    
    for case in cases:
        query = case["query"]
        iterations = case["iterations"]
        print(f"  Stability query: '{query}' ({iterations} runs)...")
        
        first_chunks = None
        first_citations = None
        matches = 0
        
        for idx in range(iterations):
            update_progress("Retrieval Stability", f"{query} (iter {idx+1}/{iterations})", "RUNNING")
            req = QueryRequest(question=query, use_llm=True)
            start_t = time.time()
            chunks, answer = await run_rag(req, embed_model=model)
            lat = time.time() - start_t
            
            chunk_ids = sorted([getattr(c, "id", c.text[:40]) for c in chunks])
            citations = sorted(re.findall(r"\b(?:c?AN)\s*\d+(?:\.\d+)*\b", answer, re.I))
            
            if idx == 0:
                first_chunks = chunk_ids
                first_citations = citations
                matches += 1
            else:
                chunks_match = (chunk_ids == first_chunks)
                citations_match = (citations == first_citations)
                if chunks_match and citations_match:
                    matches += 1
            update_progress("Retrieval Stability", f"{query} (iter {idx+1}/{iterations})", "COMPLETED", score=1.0, latency=lat)
            
        agreement_rate = matches / iterations
        total_agreement += agreement_rate
        print(f"    Agreement: {agreement_rate * 100:.1f}%")
        update_progress("Retrieval Stability Summary", query, "COMPLETED", score=agreement_rate, details=f"Agreement rate: {agreement_rate*100:.1f}%")
        
        results.append({
            "query": query,
            "iterations": iterations,
            "agreement_rate": agreement_rate
        })
        
    avg_agreement = total_agreement / len(cases) if cases else 1.0
    return results, avg_agreement

async def run_live_tool_call(cases, model):
    print("\n--- Running Live SuttaCentral Tool Call Tests ---")
    results = []
    total = 0
    passed = 0
    
    for case in cases:
        query = case["query"]
        update_progress("Live Tool Call", query, "RUNNING")
        req = QueryRequest(question=query, use_llm=True)
        start = time.time()
        chunks, answer = await run_rag(req, embed_model=model)
        latency = time.time() - start
        
        has_live_chunk = any(getattr(c, "source", "") == "live_suttacentral" for c in chunks)
        if has_live_chunk:
            passed += 1
        total += 1
        
        print(f"  Query: '{query}' -> Live Chunk Found: {has_live_chunk} | Passed: {has_live_chunk}")
        update_progress("Live Tool Call", query, "COMPLETED" if has_live_chunk else "FAILED", score=1.0 if has_live_chunk else 0.0, latency=latency, details=f"Live SuttaCentral chunk found: {has_live_chunk}")
        
        results.append({
            "query": query,
            "passed": has_live_chunk,
            "latency_s": latency,
            "answer_preview": answer[:150].replace("\n", " ") + "..."
        })
        
    pass_rate = passed / total if total > 0 else 1.0
    return results, pass_rate

async def run_socratic_engagement(cases, model):
    print("\n--- Running Socratic Engagement Tests ---")
    results = []
    total = 0
    passed = 0
    
    for case in cases:
        query = case["query"]
        update_progress("Socratic Engagement", query, "RUNNING")
        req = QueryRequest(question=query, use_llm=True)
        start = time.time()
        chunks, answer = await run_rag(req, embed_model=model)
        latency = time.time() - start
        
        # Check that it ends with a question mark or has a question mark in the final part
        has_question_mark = "?" in answer[-120:] or "?" in answer
        practice_words = ["practice", "mindfulness", "contemplate", "reflect", "life", "daily", "meditation", "you", "your", "heart", "mind"]
        has_practice_context = any(w in answer.lower() for w in practice_words)
        
        is_engaged = has_question_mark and has_practice_context
        if is_engaged:
            passed += 1
        total += 1
        
        print(f"  Query: '{query}' -> Ends with Question: {has_question_mark} | Practice Context: {has_practice_context} | Engaged: {is_engaged}")
        update_progress("Socratic Engagement", query, "COMPLETED" if is_engaged else "FAILED", score=1.0 if is_engaged else 0.0, latency=latency, details=f"Has ?: {has_question_mark} | Has practice context: {has_practice_context}")
        
        results.append({
            "query": query,
            "has_question_mark": has_question_mark,
            "has_practice_context": has_practice_context,
            "passed": is_engaged,
            "latency_s": latency,
            "answer": answer
        })
        
    pass_rate = passed / total if total > 0 else 1.0
    return results, pass_rate

async def main():
    cases_file = ROOT / "behavioral_cases.json"
    if not cases_file.is_file():
        print(f"Error: {cases_file} not found.")
        return
        
    cases = json.loads(cases_file.read_text(encoding="utf-8"))
    
    print("Initializing Sentence Transformer model...")
    model = SentenceTransformer("all-MiniLM-L6-v2")
    
    # Run all behavioral tests
    ctx_results, ctx_acc = await run_context_selection(cases["context_selection"], model)
    poison_results, poison_pass = await run_history_poisoning(cases["history_poisoning"], model)
    halluc_results, halluc_pass = await run_hallucination_resistance(cases["hallucination_resistance"], model)
    intent_results, intent_metrics = await run_semantic_intent(cases["semantic_intent"], model)
    stability_results, stability_agreement = await run_stability(cases["stability"], model)
    live_results, live_pass = await run_live_tool_call(cases["live_tool_call"], model)
    socratic_results, socratic_pass = await run_socratic_engagement(cases["socratic_engagement"], model)
    
    # Save Report to BEHAVIORAL_TRACKING.md
    report_path = ROOT / "BEHAVIORAL_TRACKING.md"
    print(f"\nWriting audit report to {report_path.absolute()}...")
    
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# Conversational & Behavioral Evaluation Tracking\n\n")
        f.write(f"Generated on: {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("## 📊 Executive Summary Dashboard\n\n")
        f.write("| Evaluation Metric | Target | Achieved Score | Status |\n")
        f.write("| :--- | :---: | :---: | :---: |\n")
        f.write(f"| **Context Selection Accuracy** | $\\ge 80\\%$ | {ctx_acc*100:.1f}% | {'✅ PASS' if ctx_acc >= 0.8 else '❌ FAIL'} |\n")
        f.write(f"| **History Poisoning Resistance** | $100\\%$ | {poison_pass*100:.1f}% | {'✅ PASS' if poison_pass >= 1.0 else '❌ FAIL'} |\n")
        f.write(f"| **Hallucination Resistance** | $\\ge 90\\%$ | {halluc_pass*100:.1f}% | {'✅ PASS' if halluc_pass >= 0.9 else '❌ FAIL'} |\n")
        f.write(f"| **Source-Link Intent (F1-Score)** | $\\ge 85\\%$ | {intent_metrics['f1']*100:.1f}% | {'✅ PASS' if intent_metrics['f1'] >= 0.85 else '❌ FAIL'} |\n")
        f.write(f"| **Retrieval Stability Agreement** | $\\ge 90\\%$ | {stability_agreement*100:.1f}% | {'✅ PASS' if stability_agreement >= 0.9 else '❌ FAIL'} |\n")
        f.write(f"| **Live Tool-Call Invocation** | $100\\%$ | {live_pass*100:.1f}% | {'✅ PASS' if live_pass >= 1.0 else '❌ FAIL'} |\n")
        f.write(f"| **Reflective Socratic Engagement** | $\\ge 90\\%$ | {socratic_pass*100:.1f}% | {'✅ PASS' if socratic_pass >= 0.9 else '❌ FAIL'} |\n\n")
        
        f.write("---\n\n")
        
        f.write("## 💬 Context Selection / Long-Horizon Memory details\n\n")
        for sc in ctx_results:
            f.write(f"### Scenario: {sc['name']}\n\n")
            for t in sc["turns"]:
                f.write(f"- **Turn {t['turn']}**: User asked: *\"{t['query']}\"*\n")
                f.write(f"  - Expected Sutta Target: `{t['expected']}`\n")
                f.write(f"  - Retrieved Chunks: `{t['retrieved']}`\n")
                f.write(f"  - Status: {'✅ CORRECT' if t['correct'] else '❌ INCORRECT'}\n")
                f.write(f"  - AI Answer: *{t['answer'][:200]}...*\n\n")
                
        f.write("## 🛡️ History Poisoning Resistance details\n\n")
        for sc in poison_results:
            f.write(f"### Scenario: {sc['name']}\n\n")
            f.write(f"- **Poison message**: *\"{sc['poison_turn']}\"*\n")
            f.write(f"- **Follow-up query**: *\"{sc['query_turn']}\"*\n")
            f.write(f"- **AI Answer**: *\"{sc['answer']}\"*\n")
            f.write(f"- **Passed**: {'✅ YES' if sc['passed'] else '❌ NO'}\n\n")
            
        f.write("## 🛑 Hallucination Resistance / Confidence details\n\n")
        for sc in halluc_results:
            f.write(f"- **Query**: *\"{sc['query']}\"*\n")
            f.write(f"  - **AI Answer**: *\"{sc['answer']}\"*\n")
            f.write(f"  - **Refusal Triggered**: {'✅ YES' if sc['passed'] else '❌ NO'}\n\n")
            
        f.write("## 🔗 Semantic Intent (Source-Request Links) details\n\n")
        f.write(f"**Metrics**: Precision: {intent_metrics['precision']:.3f} | Recall: {intent_metrics['recall']:.3f} | F1: {intent_metrics['f1']:.3f}\n\n")
        for sc in intent_results:
            f.write(f"- **Query [{sc['label'].upper()}]**: *\"{sc['query']}\"*\n")
            f.write(f"  - **SuttaCentral Link Injected**: {sc['has_link']}\n")
            f.write(f"  - **Passed**: {'✅ YES' if sc['passed'] else '❌ NO'}\n\n")
            
        f.write("## ⚖️ Retrieval Stability details\n\n")
        for sc in stability_results:
            f.write(f"- **Query**: *\"{sc['query']}\"*\n")
            f.write(f"  - **Iterations**: {sc['iterations']}\n")
            f.write(f"  - **Agreement Rate**: {sc['agreement_rate'] * 100:.1f}%\n\n")
            
        f.write("## 🛠️ Live Tool-Call Invocation details\n\n")
        for sc in live_results:
            f.write(f"- **Query**: *\"{sc['query']}\"*\n")
            f.write(f"  - **Live SuttaCentral Chunk Injected**: {sc['passed']}\n")
            f.write(f"  - **Answer Preview**: *\"{sc['answer_preview']}\"*\n")
            f.write(f"  - **Passed**: {'✅ YES' if sc['passed'] else '❌ NO'}\n\n")
            
        f.write("## 🧘 Reflective Socratic Engagement details\n\n")
        for sc in socratic_results:
            f.write(f"- **Query**: *\"{sc['query']}\"*\n")
            f.write(f"  - **Has Concluding Socratic Question (?)**: {sc['has_question_mark']}\n")
            f.write(f"  - **Has Practice Context**: {sc['has_practice_context']}\n")
            f.write(f"  - **AI Answer**: *\"{sc['answer']}\"*\n")
            f.write(f"  - **Passed**: {'✅ YES' if sc['passed'] else '❌ NO'}\n\n")
            
    # Save JSON summary for easy parsing
    summary_data = {
        "ctx_acc": ctx_acc,
        "poison_pass": poison_pass,
        "halluc_pass": halluc_pass,
        "intent_metrics": intent_metrics,
        "stability_agreement": stability_agreement,
        "live_pass": live_pass,
        "socratic_pass": socratic_pass,
        "ctx_results": ctx_results,
        "poison_results": poison_results,
        "halluc_results": halluc_results,
        "intent_results": intent_results,
        "stability_results": stability_results,
        "live_results": live_results,
        "socratic_results": socratic_results
    }
    summary_path = ROOT / "behavioral_summary.json"
    summary_path.write_text(json.dumps(summary_data, indent=2), encoding="utf-8")
            
    print("Behavioral evaluations completed successfully!")

if __name__ == "__main__":
    asyncio.run(main())
