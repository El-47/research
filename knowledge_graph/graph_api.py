"""
FastAPI server exposing the knowledge graph extractor over HTTP.
Run with: uvicorn graph_api:app --reload --port 8001
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Any, Dict

from graph_pipeline import build_graph, get_graph, clear_graph

# Create the FastAPI application instance
app = FastAPI(title="Knowledge Graph Extractor", version="1.0.0")

# Allow all origins so any frontend can talk to this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request Body ────────────────────────────────────────────────

# Request model for the /graph/build endpoint
class BuildRequest(BaseModel):
    session_id: str
    nlp: Dict[str, Any]
    council: Dict[str, Any]


# ── Endpoints ───────────────────────────────────────────────────

@app.post("/graph/build")
def build_endpoint(body: BuildRequest):
    """Extract nodes and edges from NLP + council output and return a graph."""

    # Delegate to the pipeline's graph builder
    return build_graph(body.session_id, body.nlp, body.council)


@app.get("/graph/{session_id}")
def get_endpoint(session_id: str):
    """Return the stored graph for a session."""

    # Look up the graph or raise 404 if not found
    graph = get_graph(session_id)
    if graph is None:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    return graph


@app.delete("/graph/{session_id}")
def delete_endpoint(session_id: str):
    """Remove a session's graph from memory."""

    # Clear the graph and return the result
    return clear_graph(session_id)
