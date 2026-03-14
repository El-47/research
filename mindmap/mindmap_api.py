"""
mindmap_api.py
FastAPI server exposing four endpoints for mindmap generation and retrieval.
Run with: uvicorn mindmap_api:app --reload --port 8002
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Import all pipeline functions from the pipeline module
from mindmap_pipeline import (
    generate_mindmap,
    get_mindmap,
    list_mindmaps,
    clear_session,
)

# Create the FastAPI application instance
app = FastAPI(title="Mindmap Generator API")

# Allow all origins so the API can be called from any frontend or tool
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request body models ───────────────────────────────────────────────────────

class GenerateMindmapRequest(BaseModel):
    session_id: str
    paper: dict  # single paper object; must contain paper_id field


class SessionRequest(BaseModel):
    session_id: str


# ── POST /mindmap/generate — call LLM and build mindmap for one paper ─────────
@app.post("/mindmap/generate", response_model=None)
def generate(body: GenerateMindmapRequest):
    # Reject request early if paper_id field is missing from the paper
    if not body.paper.get("paper_id"):
        raise HTTPException(status_code=400, detail="paper must have paper_id")
    # Delegate to the pipeline; this may take 10-30 seconds due to LLM call
    result = generate_mindmap(body.session_id, body.paper)
    return result


# ── GET /mindmap/{session_id}/{paper_id} — retrieve one stored mindmap ────────
@app.get("/mindmap/{session_id}/{paper_id}")
def retrieve(session_id: str, paper_id: str):
    # Look up the mindmap from the in-memory store
    mindmap = get_mindmap(session_id, paper_id)
    if mindmap is None:
        raise HTTPException(
            status_code=404,
            detail="Mindmap not found. Call POST /mindmap/generate first.",
        )
    return mindmap


# ── GET /mindmap/{session_id} — list all paper ids stored for a session ───────
@app.get("/mindmap/{session_id}")
def list_session(session_id: str):
    # Return the list of paper ids, or an empty list if session does not exist
    paper_ids = list_mindmaps(session_id)
    return {"session_id": session_id, "paper_ids": paper_ids}


# ── DELETE /mindmap/{session_id} — remove all mindmaps for a session ──────────
@app.delete("/mindmap/{session_id}")
def delete_session(session_id: str):
    # Clear the session from memory and return a confirmation
    return clear_session(session_id)
