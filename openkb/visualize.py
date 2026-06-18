"""Render the wiki's [[wikilink]] graph as a self-contained interactive HTML page."""
from __future__ import annotations

import json
from importlib import resources
from pathlib import Path

from openkb import frontmatter
from openkb.lint import _extract_wikilinks, _normalize_target

_NODE_DIRS = ("summaries", "concepts", "entities")
_FALLBACK_TYPE = {"summaries": "Summary", "concepts": "Concept", "entities": "Entity"}


def build_graph(wiki_dir: Path) -> dict:
    """Collect nodes (pages), directed edges (wikilinks), and the set of types."""
    nodes: dict[str, dict] = {}
    for sub in _NODE_DIRS:
        d = wiki_dir / sub
        if not d.exists():
            continue
        for p in sorted(d.glob("*.md")):
            nid = f"{sub}/{p.stem}"
            fm = frontmatter.parse(p.read_text(encoding="utf-8"))
            t = fm.get("type")
            t = t.strip() if isinstance(t, str) and t.strip() else _FALLBACK_TYPE[sub]
            desc = fm.get("description")
            desc = desc.strip() if isinstance(desc, str) else ""
            srcs = fm.get("sources")
            srcs = [str(s) for s in srcs] if isinstance(srcs, list) else []
            nodes[nid] = {"id": nid, "label": p.stem, "type": t,
                          "description": desc, "sources": srcs, "out": 0, "in": 0}

    norm = {_normalize_target(nid): nid for nid in nodes}
    edges: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for sub in _NODE_DIRS:
        d = wiki_dir / sub
        if not d.exists():
            continue
        for p in sorted(d.glob("*.md")):
            src = f"{sub}/{p.stem}"
            for raw in _extract_wikilinks(p.read_text(encoding="utf-8")):
                tgt = norm.get(_normalize_target(raw))
                if not tgt or tgt == src or (src, tgt) in seen:
                    continue
                seen.add((src, tgt))
                edges.append({"source": src, "target": tgt})
                nodes[src]["out"] += 1
                nodes[tgt]["in"] += 1

    types = sorted({n["type"] for n in nodes.values()})
    return {"nodes": list(nodes.values()), "edges": edges, "types": types}


def render_html(graph: dict) -> str:
    """Inject the graph as JSON into the self-contained HTML template."""
    template = resources.files("openkb").joinpath("templates/graph.html").read_text(encoding="utf-8")
    data = json.dumps(graph, ensure_ascii=False).replace("</", "<\\/")  # avoid </script> breakout
    return template.replace("__GRAPH_DATA__", data)
