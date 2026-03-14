"""
Knowledge graph extractor — takes raw NLP + council output,
extracts nodes and edges, returns a graph JSON.
"""

import re
from typing import Any, Dict, List, Tuple


# ────────────────────────────────────────────────────────────────
# 1. HELPERS
# ────────────────────────────────────────────────────────────────

def normalize_id(prefix: str, text: str) -> str:
    """Create a deterministic node id from a prefix and free-text label."""
    # Strip non-alphanumeric chars, collapse whitespace, truncate to 40 chars
    clean: str = re.sub(r'[^a-z0-9 ]', '', text.lower().strip())
    slug: str = re.sub(r'\s+', '_', clean.strip())
    result: str = slug[0:40]
    return f"{prefix}_{result}"


def claims_similar(text_a: str, text_b: str) -> bool:
    """Check if two claim texts share enough keywords (Jaccard >= 0.25)."""
    # normalize both texts
    words_a = set(text_a.lower().split())
    words_b = set(text_b.lower().split())
    # remove common stop words
    stop = {'the','a','an','is','are','was','were','of','in',
            'to','and','or','for','with','that','this','it',
            'by','on','at','from','as','be','been','has','have',
            'their','they','its','which','when','where','how',
            'can','will','would','should','could','not','no'}
    words_a -= stop
    words_b -= stop
    if not words_a or not words_b:
        return False
    # jaccard similarity
    intersection = words_a & words_b
    union = words_a | words_b
    return len(intersection) / len(union) >= 0.25


def _make_node(node_id: str, node_type: str, label: str,
               properties: dict | None = None) -> dict:
    """Build a node dict with the standard shape."""
    return {
        "id": node_id,
        "type": node_type,
        "label": label,
        "properties": properties or {},
    }


def _make_edge(source: str, target: str, relation: str,
               properties: dict | None = None) -> dict:
    """Build an edge dict with the standard shape."""
    return {
        "source": source,
        "target": target,
        "relation": relation,
        "properties": properties or {},
    }


# ────────────────────────────────────────────────────────────────
# 2. NLP EXTRACTOR
# ────────────────────────────────────────────────────────────────

def extract_nlp_nodes_edges(
    nlp_input: dict, session_id: str
) -> Tuple[List[dict], List[dict]]:
    """Extract paper, method, and dataset nodes from NLP output."""
    nodes: List[dict] = []
    edges: List[dict] = []

    # Track node ids already created so we skip duplicates
    seen_ids: set = set()

    # Pull the papers list from the nested NLP structure
    papers = nlp_input.get("aggregated_extraction", {}).get("papers", [])

    for paper in papers:
        # Read paper-level identifiers safely
        paper_id = paper.get("paper_id", "")
        title = paper.get("title", "untitled")
        abstract = paper.get("abstract", "")

        # Skip papers with no id
        if not paper_id:
            continue

        # Create the paper node with abstract snippet in properties
        if paper_id not in seen_ids:
            nodes.append(_make_node(paper_id, "paper", title, {
                "abstract_snippet": abstract[:200],
                "citations_count": len(paper.get("citations", [])),
            }))
            seen_ids.add(paper_id)

        # Create dataset nodes and edges from the datasets list
        for ds_name in paper.get("datasets", []):
            if not ds_name:
                continue
            ds_id = normalize_id("dataset", ds_name)
            if ds_id not in seen_ids:
                nodes.append(_make_node(ds_id, "dataset", ds_name))
                seen_ids.add(ds_id)
            edges.append(_make_edge(paper_id, ds_id, "uses_dataset"))

        # Create method nodes and edges from the methods list
        for method_name in paper.get("methods", []):
            if not method_name:
                continue
            m_id = normalize_id("method", method_name)
            if m_id not in seen_ids:
                nodes.append(_make_node(m_id, "method", method_name))
                seen_ids.add(m_id)
            edges.append(_make_edge(paper_id, m_id, "uses_method"))

    return nodes, edges


# ────────────────────────────────────────────────────────────────
# 3. COUNCIL EXTRACTOR
# ────────────────────────────────────────────────────────────────

def extract_council_nodes_edges(
    council_input: dict, session_id: str
) -> Tuple[List[dict], List[dict]]:
    """Extract gap, experiment, contradiction, and method nodes from council output."""
    nodes: List[dict] = []
    edges: List[dict] = []

    # Track node ids already created so we skip duplicates
    seen_ids: set = set()

    # Track edge keys to avoid duplicate edges within this function
    seen_edges: set = set()

    # ── 3a. Global claim summary ────────────────────────────────
    # Store claim info on paper nodes (create if missing)
    global_claims: List[dict] = council_input.get("global_claim_summary", [])
    for item in global_claims:
        paper_id = item.get("paper_id", "")
        if not paper_id:
            continue
        claim_text = item.get("claim_text", "")
        confidence = item.get("confidence_score", None)
        if paper_id not in seen_ids:
            nodes.append(_make_node(paper_id, "paper", paper_id, {
                "claim_text": claim_text,
                "confidence_score": confidence,
            }))
            seen_ids.add(paper_id)

    # Create agrees_with edges between papers whose claims are similar and confident
    for i in range(len(global_claims)):
        for j in range(i + 1, len(global_claims)):
            entry_i = global_claims[i]
            entry_j = global_claims[j]
            pid_i = entry_i.get("paper_id", "")
            pid_j = entry_j.get("paper_id", "")
            # Skip if same paper or either paper node does not exist
            if not pid_i or not pid_j or pid_i == pid_j:
                continue
            if pid_i not in seen_ids or pid_j not in seen_ids:
                continue
            conf_i = entry_i.get("confidence_score", 0)
            conf_j = entry_j.get("confidence_score", 0)
            if (conf_i or 0) < 0.7 or (conf_j or 0) < 0.7:
                continue
            text_a = entry_i.get("claim_text", "")
            text_b = entry_j.get("claim_text", "")
            if claims_similar(text_a, text_b):
                # Compute similarity for edge properties
                words_a = set(text_a.lower().split())
                words_b = set(text_b.lower().split())
                stop = {'the','a','an','is','are','was','were','of','in',
                        'to','and','or','for','with','that','this','it',
                        'by','on','at','from','as','be','been','has','have',
                        'their','they','its','which','when','where','how',
                        'can','will','would','should','could','not','no'}
                words_a -= stop
                words_b -= stop
                intersection = words_a & words_b
                union = words_a | words_b
                jaccard: float = len(intersection) / len(union) if union else 0.0
                sim = round(jaccard, 2)
                edge_key = (pid_i, pid_j, "agrees_with")
                if edge_key not in seen_edges:
                    edges.append(_make_edge(pid_i, pid_j, "agrees_with", {
                        "confidence_i": conf_i,
                        "confidence_j": conf_j,
                        "similarity": sim,
                    }))
                    seen_edges.add(edge_key)

    # ── 3b. Method comparison analysis ──────────────────────────
    # Extract method nodes from model_class fields
    for item in council_input.get("method_comparison_analysis", []):
        paper_id = item.get("paper_id", "")
        model_class = item.get("model_class", "")
        if not model_class:
            continue
        m_id = normalize_id("method", model_class)
        metrics = item.get("evaluation_metrics", {})
        if m_id not in seen_ids:
            nodes.append(_make_node(m_id, "method", model_class, {
                "evaluation_metrics": metrics,
            }))
            seen_ids.add(m_id)
        # Link paper to method if paper_id is available
        if paper_id:
            edges.append(_make_edge(paper_id, m_id, "uses_method"))

    # ── 3c. Contradiction report ────────────────────────────────
    # Create contradiction nodes and link involved papers
    for idx, item in enumerate(council_input.get("contradiction_report", [])):
        c_id = f"contradiction_{idx:03d}"
        description = item.get("description", "")
        severity = item.get("severity", "")
        confidence = item.get("confidence", None)
        if c_id not in seen_ids:
            nodes.append(_make_node(c_id, "contradiction", description[:60], {
                "description": description,
                "severity": severity,
                "confidence": confidence,
            }))
            seen_ids.add(c_id)

        paper_ids = item.get("paper_ids", [])
        # Link each involved paper to the contradiction
        for pid in paper_ids:
            if pid:
                edges.append(_make_edge(pid, c_id, "has_contradiction", {
                    "severity": severity,
                }))
        # If two or more papers, also create a direct contradicts edge
        if len(paper_ids) >= 2:
            edges.append(_make_edge(paper_ids[0], paper_ids[1], "compares_with"))

    # ── 3d. Ranked research gaps ────────────────────────────────
    # Create gap nodes and link related papers
    for idx, item in enumerate(council_input.get("ranked_research_gaps", [])):
        g_id = f"gap_{idx:03d}"
        description = item.get("description", "")
        gap_type = item.get("gap_type", "")
        priority = item.get("priority_score", item.get("priority", ""))
        experiments = item.get("suggested_experiments", [])
        if g_id not in seen_ids:
            nodes.append(_make_node(g_id, "gap", description[:60], {
                "description": description,
                "gap_type": gap_type,
                "priority_score": priority,
                "suggested_experiments": "; ".join(experiments) if experiments else "",
            }))
            seen_ids.add(g_id)
        # Link each related paper to the gap
        for pid in item.get("related_paper_ids", []):
            if pid:
                edges.append(_make_edge(pid, g_id, "has_gap"))

    # ── 3e. Actionable experiment suggestions ───────────────────
    # Create experiment nodes, link to datasets, methods, and gaps
    gap_nodes = [n for n in nodes if n["type"] == "gap"]
    for idx, item in enumerate(council_input.get("actionable_experiment_suggestions", [])):
        e_id = f"exp_{idx:03d}"
        title = item.get("title", item.get("description", "experiment"))
        hypothesis = item.get("hypothesis", "")
        outcome = item.get("expected_outcome", "")
        priority = item.get("priority_score", "")
        if e_id not in seen_ids:
            nodes.append(_make_node(e_id, "experiment", title[:60], {
                "title": title,
                "hypothesis": hypothesis,
                "expected_outcome": outcome,
                "priority_score": priority,
            }))
            seen_ids.add(e_id)

        # Link experiment to required datasets
        for ds_name in item.get("datasets", []):
            if not ds_name:
                continue
            ds_id = normalize_id("dataset", ds_name)
            if ds_id not in seen_ids:
                nodes.append(_make_node(ds_id, "dataset", ds_name))
                seen_ids.add(ds_id)
            edges.append(_make_edge(e_id, ds_id, "requires_dataset"))

        # Link experiment to methods it uses
        for method_name in item.get("methods", []):
            if not method_name:
                continue
            m_id = normalize_id("method", method_name)
            if m_id not in seen_ids:
                nodes.append(_make_node(m_id, "method", method_name))
                seen_ids.add(m_id)
            edges.append(_make_edge(e_id, m_id, "uses_method"))

        # Link experiment to matching gaps by simple word overlap
        title_words = set(title.lower().split())
        for gap_node in gap_nodes:
            gap_desc_words = set(gap_node["properties"].get("description", "").lower().split())
            # If any word from the experiment title appears in the gap description
            if title_words & gap_desc_words:
                edges.append(_make_edge(e_id, gap_node["id"], "addresses_gap"))

    # ── 3f. Evidence strength mapping — replication detection ────
    # Create replicates edges between papers testing the same claim with strong evidence
    from collections import defaultdict
    claim_groups: Dict[Any, List[dict]] = defaultdict(list)
    for item in council_input.get("evidence_strength_mapping", []):
        claim_idx = item.get("claim_index")
        if claim_idx is not None:
            claim_groups[claim_idx].append(item)

    for claim_idx, group in claim_groups.items():
        if len(group) < 2:
            continue
        strong_papers = [e for e in group if e.get("statistical_strength") == "strong"]
        moderate_papers = [e for e in group if e.get("statistical_strength") == "moderate"]

        if len(strong_papers) >= 2:
            # All strong-strong pairs get a replicates edge
            for si in range(len(strong_papers)):
                for sj in range(si + 1, len(strong_papers)):
                    pid_a = strong_papers[si].get("paper_id", "")
                    pid_b = strong_papers[sj].get("paper_id", "")
                    if not pid_a or not pid_b or pid_a == pid_b:
                        continue
                    if pid_a not in seen_ids or pid_b not in seen_ids:
                        continue
                    edge_key = (pid_a, pid_b, "replicates")
                    if edge_key not in seen_edges:
                        edges.append(_make_edge(pid_a, pid_b, "replicates", {
                            "claim_index": claim_idx,
                            "statistical_strength": "strong",
                        }))
                        seen_edges.add(edge_key)

        elif len(strong_papers) == 1 and len(moderate_papers) >= 1:
            # Single strong paper replicates each moderate paper (partial)
            strong_pid = strong_papers[0].get("paper_id", "")
            if not strong_pid or strong_pid not in seen_ids:
                continue
            for mp in moderate_papers:
                mod_pid = mp.get("paper_id", "")
                if not mod_pid or mod_pid == strong_pid:
                    continue
                if mod_pid not in seen_ids:
                    continue
                edge_key = (strong_pid, mod_pid, "replicates")
                if edge_key not in seen_edges:
                    edges.append(_make_edge(strong_pid, mod_pid, "replicates", {
                        "claim_index": claim_idx,
                        "statistical_strength": "partial",
                    }))
                    seen_edges.add(edge_key)

    return nodes, edges


# ────────────────────────────────────────────────────────────────
# 4. GRAPH BUILDER + SESSION STORE
# ────────────────────────────────────────────────────────────────

# Global in-memory store keyed by session_id
sessions: Dict[str, dict] = {}


def build_graph(session_id: str, nlp_input: dict, council_input: dict) -> dict:
    """Merge NLP + council extractions into one deduplicated graph."""

    # Extract nodes and edges from both sources
    nlp_nodes, nlp_edges = extract_nlp_nodes_edges(nlp_input, session_id)
    council_nodes, council_edges = extract_council_nodes_edges(council_input, session_id)

    # Merge nodes — deduplicate by id, update properties on collision
    node_map: Dict[str, dict] = {}
    for node in nlp_nodes + council_nodes:
        nid = node["id"]
        if nid in node_map:
            # Keep existing values, add any new non-null properties
            existing_props = node_map[nid]["properties"]
            for k, v in node["properties"].items():
                if v is not None and k not in existing_props:
                    existing_props[k] = v
        else:
            node_map[nid] = node

    # Merge edges — deduplicate by (source, target, relation)
    edge_set: set = set()
    merged_edges: List[dict] = []
    for edge in nlp_edges + council_edges:
        key = (edge["source"], edge["target"], edge["relation"])
        if key not in edge_set:
            edge_set.add(key)
            merged_edges.append(edge)

    # Build final node list from the deduplicated map
    merged_nodes = list(node_map.values())

    # Compute stats for the graph summary
    node_types: Dict[str, int] = {}
    for n in merged_nodes:
        node_types[n["type"]] = node_types.get(n["type"], 0) + 1

    edge_types: Dict[str, int] = {}
    for e in merged_edges:
        edge_types[e["relation"]] = edge_types.get(e["relation"], 0) + 1

    # Assemble the complete graph dict
    graph = {
        "session_id": session_id,
        "nodes": merged_nodes,
        "edges": merged_edges,
        "stats": {
            "total_nodes": len(merged_nodes),
            "total_edges": len(merged_edges),
            "node_types": node_types,
            "edge_types": edge_types,
        },
    }

    # Store the graph in the in-memory session registry
    sessions[session_id] = graph

    return graph


def get_graph(session_id: str) -> dict | None:
    """Return the stored graph for a session, or None if not found."""
    return sessions.get(session_id)


def clear_graph(session_id: str) -> dict:
    """Remove a session's graph from memory."""
    # Delete if it exists, silently ignore if not
    sessions.pop(session_id, None)
    return {"session_id": session_id, "status": "cleared"}
