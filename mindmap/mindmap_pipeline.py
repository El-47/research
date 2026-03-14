"""
mindmap_pipeline.py
Generates structured mindmaps from research paper data using an LLM.
"""

import json
import re
import httpx
from typing import Any

# ── Global in-memory store: sessions[session_id][paper_id] = mindmap_dict ──
sessions: dict = {}

# Valid node types for mindmap nodes
VALID_TYPES = {"root", "problem", "method", "component", "finding",
               "dataset", "limitation", "detail"}

# LLM endpoint details
LLM_URL = "http://164.52.193.157/api/generate"
LLM_MODEL = "phi3:14b"


# ── Build the prompt string from paper fields ────────────────────────────────
def build_prompt(paper: dict) -> str:
    # Extract fields with safe defaults, truncate long ones to save tokens
    title = paper.get("title", "")
    abstract = paper.get("abstract", "")[:500]
    methodology = paper.get("methodology", "")[:400]
    results = paper.get("results", "")[:300]
    conclusion = paper.get("conclusion", "")[:300]

    # Join first 5 claims and all datasets into readable strings
    raw_claims = paper.get("claims", [])
    claims = " | ".join(raw_claims[:5]) if isinstance(raw_claims, list) else str(raw_claims)[:300]
    raw_datasets = paper.get("datasets", [])
    datasets = ", ".join(raw_datasets) if isinstance(raw_datasets, list) else str(raw_datasets)[:200]

    # Fill the prompt template with real paper values
    return f"""You are a research paper analyst. Convert this paper data into a mindmap JSON structure.

Paper Title: {title}
Abstract: {abstract}
Methodology: {methodology}
Results: {results}
Conclusion: {conclusion}
Key Claims: {claims}
Datasets: {datasets}

Return ONLY a valid JSON object with this exact structure.
No explanation, no markdown, no code blocks, just raw JSON:
{{
  "root": "short paper title max 60 chars",
  "children": [
    {{
      "id": "problem",
      "label": "Problem",
      "type": "problem",
      "children": [
        {{"id": "problem_0", "label": "main problem in 10 words max", "type": "detail", "children": []}}
      ]
    }},
    {{
      "id": "methodology",
      "label": "Methodology",
      "type": "method",
      "children": [
        {{"id": "method_0", "label": "method component in 8 words max", "type": "component", "children": []}}
      ]
    }},
    {{
      "id": "findings",
      "label": "Key Findings",
      "type": "finding",
      "children": [
        {{"id": "finding_0", "label": "key finding in 10 words max", "type": "detail", "children": []}}
      ]
    }},
    {{
      "id": "datasets",
      "label": "Datasets",
      "type": "dataset",
      "children": [
        {{"id": "dataset_0", "label": "dataset name", "type": "detail", "children": []}}
      ]
    }},
    {{
      "id": "limitations",
      "label": "Limitations",
      "type": "limitation",
      "children": [
        {{"id": "limitation_0", "label": "limitation in 10 words max", "type": "detail", "children": []}}
      ]
    }}
  ]
}}

Fill each section with real data from the paper.
Keep all labels under 60 characters.
Maximum 5 children per section.
Return raw JSON only.
"""


# ── Send the prompt to the LLM and return the raw response text ──────────────
def call_llm(prompt: str) -> str:
    # POST to the LLM API with the required body format
    response = httpx.post(
        LLM_URL,
        headers={"Content-Type": "application/json"},
        json={"model": LLM_MODEL, "prompt": prompt, "stream": False},
        timeout=60.0,
    )
    # Raise an error if the server returned a non-200 status
    if response.status_code != 200:
        raise Exception(f"LLM API error: status {response.status_code}, body: {response.text[:200]}")
    # Extract the generated text from the response JSON
    return response.json()["response"]


# ── Try multiple strategies to extract a JSON dict from raw LLM text ─────────
def parse_mindmap_json(raw_text: str) -> dict | None:
    # Strategy 1: try parsing the text directly as JSON
    try:
        return json.loads(raw_text.strip())
    except Exception:
        pass

    # Strategy 2: find the outermost { } braces and parse that substring
    try:
        first = raw_text.index("{")
        last = raw_text.rindex("}")
        return json.loads(raw_text[first:last + 1])
    except Exception:
        pass

    # Strategy 3: look for a ```json ... ``` markdown code block
    try:
        match = re.search(r"```json\s*([\s\S]*?)```", raw_text)
        if match:
            return json.loads(match.group(1).strip())
    except Exception:
        pass

    # All strategies failed — return None so the caller uses a fallback
    return None


# ── Validate and clean a parsed mindmap dict, adding required fields ──────────
def validate_mindmap(parsed: dict, paper: dict, session_id: str) -> dict:
    # Get root label, fall back to paper title, truncate to 60 chars
    root = (parsed.get("root") or paper.get("title", "Unknown"))[:60]

    # Get children list, default to empty list if missing or wrong type
    children = parsed.get("children", [])
    if not isinstance(children, list):
        children = []

    # Track all ids we have seen to detect duplicates
    seen_ids: set = set()

    # Clean each top-level child node
    cleaned_children = []
    for idx, child in enumerate(children[:5]):
        if not isinstance(child, dict):
            continue

        # Ensure every child has a valid id, label, type, and children list
        cid = child.get("id") or f"section_{idx}"
        if cid in seen_ids:
            cid = f"{cid}_{idx}"
        seen_ids.add(cid)

        clabel = (child.get("label") or cid)[:60]
        ctype = child.get("type", "detail")
        if ctype not in VALID_TYPES:
            ctype = "detail"
        grandchildren_raw = child.get("children", [])
        if not isinstance(grandchildren_raw, list):
            grandchildren_raw = []

        # Clean each grandchild node the same way
        cleaned_grand = []
        for gidx, grand in enumerate(grandchildren_raw[:5]):
            if not isinstance(grand, dict):
                continue
            gid = grand.get("id") or f"{cid}_{gidx}"
            if gid in seen_ids:
                gid = f"{gid}_{gidx}"
            seen_ids.add(gid)
            glabel = (grand.get("label") or gid)[:60]
            gtype = grand.get("type", "detail")
            if gtype not in VALID_TYPES:
                gtype = "detail"
            cleaned_grand.append({
                "id": gid,
                "label": glabel,
                "type": gtype,
                "children": [],
            })

        cleaned_children.append({
            "id": cid,
            "label": clabel,
            "type": ctype,
            "children": cleaned_grand,
        })

    # Return the complete enriched mindmap dict
    return {
        "session_id": session_id,
        "paper_id": paper.get("paper_id", "unknown"),
        "title": paper.get("title", "Unknown Paper"),
        "root": root,
        "children": cleaned_children,
    }


# ── Main entry point: generate or return cached mindmap for a paper ───────────
def generate_mindmap(session_id: str, paper: dict) -> dict:
    paper_id = paper.get("paper_id", "unknown")

    # Return cached result immediately if this paper was already processed
    cached = sessions.get(session_id, {}).get(paper_id)
    if cached:
        return cached

    # Build the LLM prompt from the paper's fields
    prompt = build_prompt(paper)

    parsed = None
    try:
        # Call the LLM and try to parse the returned JSON
        raw_text = call_llm(prompt)
        parsed = parse_mindmap_json(raw_text)
    except Exception:
        # LLM call failed (timeout, network error, etc.) — fall through to fallback
        parsed = None

    # Build a basic fallback mindmap if LLM parsing failed for any reason
    if parsed is None:
        parsed = {
            "root": paper.get("title", "Unknown")[:60],
            "children": [
                {
                    "id": "abstract",
                    "label": "Abstract",
                    "type": "problem",
                    "children": [
                        {
                            "id": "abstract_0",
                            "label": paper.get("abstract", "")[:60],
                            "type": "detail",
                            "children": [],
                        }
                    ],
                }
            ],
        }

    # Validate and enrich the parsed (or fallback) mindmap
    result = validate_mindmap(parsed, paper, session_id)

    # Store result in the in-memory session dict
    if session_id not in sessions:
        sessions[session_id] = {}
    sessions[session_id][paper_id] = result

    return result


# ── Return a single stored mindmap by session and paper id ────────────────────
def get_mindmap(session_id: str, paper_id: str) -> dict | None:
    return sessions.get(session_id, {}).get(paper_id)


# ── Return all paper ids stored for a session ─────────────────────────────────
def list_mindmaps(session_id: str) -> list:
    return list(sessions.get(session_id, {}).keys())


# ── Remove all mindmaps for a session from memory ─────────────────────────────
def clear_session(session_id: str) -> dict:
    sessions.pop(session_id, None)
    return {"session_id": session_id, "status": "cleared"}
