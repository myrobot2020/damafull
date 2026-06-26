import lancedb
import time
from typing import Any, List, Optional
from ..settings import settings
from ..models import Chunk
from ..utils.debug import dbg

_db = None

def get_lance_db():
    global _db
    if _db is None:
        if not settings.LANCE_DB_PATH.exists():
            dbg("H1", "lance.py", f"LanceDB directory missing: {settings.LANCE_DB_PATH}")
            return None
        try:
            _db = lancedb.connect(str(settings.LANCE_DB_PATH))
        except Exception as e:
            dbg("H1", "lance.py", f"Failed to connect to LanceDB: {e}")
            return None
    return _db

def retrieve_lance(
    query: str,
    k: int,
    embed_model: Any = None,
    q_emb: Optional[List[float]] = None,
    allowed_layers: Optional[List[str]] = None
) -> List[Chunk]:
    """Retrieves from the sutta_knowledge table in LanceDB."""
    start_t = time.time()
    db = get_lance_db()
    if not db:
        return []

    try:
        if "sutta_knowledge" not in db.table_names():
            dbg("H2", "lance.py", "sutta_knowledge table not found in LanceDB")
            return []

        tbl = db.open_table("sutta_knowledge")

        # Ensure we have an embedding
        if q_emb is None and embed_model is not None:
            q_emb = embed_model.encode([query])[0].tolist()

        if q_emb is None:
            dbg("H1", "lance.py", "No embedding available for Lance search")
            return []

        # Vector search (fetch extra rows to account for filtered MCQs/layers)
        fetch_limit = max(k * 4, 150)
        vec_df = tbl.search(q_emb).limit(fetch_limit).to_pandas()

        # Hybrid lexical fallback to fetch relevant matches missed by vector embeddings
        from ..utils.strings import tokenize_query
        import pandas as pd
        tokens = tokenize_query(query)
        if tokens:
            tokens_lower = [t.lower() for t in tokens]
            all_df = tbl.to_pandas()
            
            def get_match_score(row):
                text = str(row.get("text", "")).lower()
                suttaid = str(row.get("suttaid", "")).lower()
                commentary_id = str(row.get("commentary_id", "")).lower()
                score = 0.0
                for tok in tokens_lower:
                    if tok in text:
                        score += 1.0
                    if tok in suttaid or tok in commentary_id:
                        score += 5.0
                return score
            
            all_df["lex_score"] = all_df.apply(get_match_score, axis=1)
            lex_df = all_df[all_df["lex_score"] > 0.0]
            lex_df = lex_df.sort_values(by="lex_score", ascending=False).head(fetch_limit)
            
            combined_rows = {}
            for _, row in vec_df.iterrows():
                row_id = row.get("id")
                combined_rows[row_id] = row
                
            for _, row in lex_df.iterrows():
                row_id = row.get("id")
                if row_id in combined_rows:
                    # If it's already in vec_df but has poor vector distance, boost it by setting distance to 0.1
                    combined_rows[row_id]["_distance"] = min(float(combined_rows[row_id].get("_distance", 1.0)), 0.1)
                else:
                    row_copy = row.copy()
                    row_copy["_distance"] = 0.1  # Set a low distance for keyword-only matches so they survive similarity filter
                    combined_rows[row_id] = row_copy
                    
            results = pd.DataFrame(combined_rows.values())
            if not results.empty and "_distance" in results.columns:
                results = results.sort_values(by="_distance", ascending=True)
        else:
            results = vec_df

        from ..utils.strings import normalize_suttaid_an1, normalize_commentary_id

        chunks = []
        for _, row in results.iterrows():
            row_id = str(row.get("id", "")).lower()
            if "_mcq" in row_id:
                continue

            kind = str(row.get("kind", "sutta")).lower()
            epistemic_layer = str(row.get("epistemic_layer", "derivative")).strip().lower()
            if kind == "commentary" and epistemic_layer == "derivative":
                epistemic_layer = "commentary"

            # Epistemic Layer Filtering
            if allowed_layers is not None:
                allowed_norm = [l.lower() for l in allowed_layers]
                if epistemic_layer not in allowed_norm:
                    continue

            # Cap at k chunks
            if len(chunks) >= k:
                break

            # 1. Map and Normalize Metadata
            raw_sid = str(row.get("suttaid", "")).strip()
            kind = str(row.get("kind", "sutta")).lower()
            vid = "" # No vid column exists in damalance schema

            # Canonical IDs (AN 5.22.213)
            sid = normalize_suttaid_an1(raw_sid)
            raw_cid = str(row.get("commentary_id", "")).strip()
            if not raw_cid:
                raw_cid = "can " + raw_sid
            cid = normalize_commentary_id(raw_cid)

            # 2. Reconstruct Gold Standard Text Format
            # This is the "magic" that makes citations and pairing work
            raw_text = str(row.get("text", "")).strip()

            if kind == "commentary":
                formatted_text = f"TEACHER COMMENTARY:\n{raw_text}"
            else:
                formatted_text = f"SUTTA:\n{raw_text}"

            # 3. Build Chunk
            source = "damalance"
            if vid:
                source += f" (vid:{vid})"

            chunks.append(Chunk(
                source=source,
                suttaid=sid,
                commentary_id=cid,
                kind=kind,
                book=str(row.get("book", "all")).strip(),
                distance=float(row.get("_distance", 1.0)),
                text=formatted_text,
                epistemic_layer=epistemic_layer
            ))

        duration = time.time() - start_t
        if duration > 0.5:
            dbg("H4", "lance.py", f"Slow Lance search: {duration:.2f}s")

        return chunks

    except Exception as e:
        dbg("H1", "lance.py", f"Lance search failed: {e}")
        return []
