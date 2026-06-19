#!/usr/bin/env python3
"""
Query a wiki project using Groq (free API, llama-3.3-70b).

Two query modes:
  --mode fast       (default) Search entities/concepts first for speed.
                    Escalates to sources automatically if info is insufficient.
  --mode extensive  Search source full texts directly, guided by Summary+Key claims.

Usage:
  python3 tools/query.py <project> "<query>" [--mode fast|extensive]
  python3 tools/query.py VU_Amsterdam "chi è Mazzoleni?"
  python3 tools/query.py VU_Amsterdam "quali valori numerici usa per il decay?" --mode extensive

Requires:
  GROQ_API_KEY environment variable (get it at console.groq.com)
"""

import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
MODEL = "llama-3.3-70b-versatile"
MAX_PAGES = 5
CHUNK_CHARS = 5000
INSUFFICIENT_MARKER = "RISPOSTA_INSUFFICIENTE"


# ---------------------------------------------------------------------------
# Wiki loading
# ---------------------------------------------------------------------------

def wiki_dir(project_name: str) -> Path:
    d = REPO_ROOT / "projects" / project_name / "wiki"
    if not d.exists():
        print(f"Errore: wiki non trovata in {d}", file=sys.stderr)
        sys.exit(1)
    return d


def _extract_section(lines: list[str], heading: str) -> str:
    inside = False
    collected = []
    for line in lines:
        if line.strip().lower().startswith("## " + heading.lower()):
            inside = True
            continue
        if inside:
            if line.startswith("## "):
                break
            if line.strip():
                collected.append(line.strip())
    return " ".join(collected)[:300]


def build_index(project_name: str, categories: list[str] | None = None) -> tuple[str, dict[str, Path]]:
    """Return (index_text, slug_to_path), optionally filtered by category."""
    base = wiki_dir(project_name)
    all_cats = ["sources", "entities", "concepts", "synthesis"]
    include = set(categories or all_cats)
    sections: dict[str, list[str]] = {c: [] for c in all_cats}
    slug_to_path: dict[str, Path] = {}

    for md_file in sorted(base.rglob("*.md")):
        rel = md_file.relative_to(base)
        if rel.name in ("log.md", "index.md"):
            continue
        category = rel.parts[0] if len(rel.parts) > 1 else "other"
        if category not in include:
            continue
        slug = rel.stem
        slug_to_path[slug] = md_file

        lines = md_file.read_text(encoding="utf-8").splitlines()
        title = next((l.lstrip("# ") for l in lines if l.startswith("#")), slug)

        if category == "sources":
            summary = _extract_section(lines, "summary")
            claims = _extract_section(lines, "key claims")
            entry = f"- **{slug}** — {title}\n  Summary: {summary}\n  Key claims: {claims}"
        else:
            overview = _extract_section(lines, "overview") or _extract_section(lines, "definition")
            if not overview:
                overview = next((l for l in lines[2:] if l.strip() and not l.startswith("#")), "")[:200]
            entry = f"- **{slug}** — {title}: {overview}"

        if category in sections:
            sections[category].append(entry)

    lines_out = ["# Wiki index\n"]
    for cat in all_cats:
        if sections[cat]:
            lines_out.append(f"## {cat.capitalize()}")
            lines_out.extend(sections[cat])
            lines_out.append("")

    return "\n".join(lines_out), slug_to_path


def load_page_fast(path: Path) -> str:
    """Fast mode: full content for entities/concepts (already small)."""
    return path.read_text(encoding="utf-8")


def load_page_extensive(path: Path) -> str:
    """Extensive mode: only Full text for sources, full content for others."""
    content = path.read_text(encoding="utf-8")
    if "sources" in path.parts and "## Full text" in content:
        title = content.splitlines()[0]
        full_text = content.split("## Full text", 1)[1]
        return f"{title}\n\n## Full text{full_text}"
    return content


# ---------------------------------------------------------------------------
# Groq calls
# ---------------------------------------------------------------------------

def get_groq_client():
    from groq import Groq
    from pathlib import Path as _Path
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        dotfile = _Path.home() / ".groq_api_key"
        if dotfile.exists():
            api_key = dotfile.read_text().strip()
    if not api_key:
        print("Errore: GROQ_API_KEY non impostata. Ottienila su https://console.groq.com", file=sys.stderr)
        sys.exit(1)
    return Groq(api_key=api_key)


def select_pages(client, index: str, query: str, hint: str = "") -> list[str]:
    prompt = f"""\
Hai l'indice di una wiki personale. Seleziona le pagine più rilevanti per rispondere alla domanda.
{hint}
Rispondi SOLO con un oggetto JSON: {{"pages": ["slug1", "slug2", ...]}}
Massimo {MAX_PAGES} slug esatti (senza .md).

Indice:
{index}

Domanda: {query}"""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    try:
        return json.loads(response.choices[0].message.content).get("pages", [])
    except (json.JSONDecodeError, KeyError):
        return []


def _chunks(text: str, size: int) -> list[str]:
    parts = []
    while len(text) > size:
        cut = text.rfind("\n", 0, size)
        if cut == -1:
            cut = size
        parts.append(text[:cut])
        text = text[cut:].lstrip("\n")
    if text:
        parts.append(text)
    return parts


def extract_from_chunk(client, chunk: str, query: str, label: str) -> str:
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "Estrai dal testo SOLO le informazioni rilevanti per la domanda. "
                    "Se il testo non contiene nulla di rilevante, rispondi esattamente: NESSUNA_INFO_RILEVANTE"
                ),
            },
            {"role": "user", "content": f"Testo ({label}):\n{chunk}\n\nDomanda: {query}"},
        ],
    )
    return response.choices[0].message.content


def answer_from_context(client, context_parts: list[tuple[str, str]], query: str,
                        allow_escalation: bool = False) -> str:
    """Answer query from (slug, content) pairs, chunking large pages."""
    all_extractions = []

    for slug, context in context_parts:
        token_est = len(context) // 4
        if token_est <= 8000:
            all_extractions.append(f"[Da [[{slug}]]]\n{context}")
        else:
            print(f"  Chunking [[{slug}]] ({token_est:,} token)...")
            chunks = _chunks(context, CHUNK_CHARS)
            for i, chunk in enumerate(chunks, 1):
                print(f"    → chunk {i}/{len(chunks)}...", end=" ", flush=True)
                result = extract_from_chunk(client, chunk, query, f"{slug} {i}/{len(chunks)}")
                if result.strip() != "NESSUNA_INFO_RILEVANTE":
                    all_extractions.append(f"[Da [[{slug}]], parte {i}]\n{result}")
                    print("rilevante")
                else:
                    print("nessuna info")

    if not all_extractions:
        if allow_escalation:
            return INSUFFICIENT_MARKER
        return "Non ho trovato informazioni rilevanti nei documenti selezionati."

    combined = "\n\n---\n\n".join(all_extractions)
    escalation_instruction = (
        f"Se le informazioni non sono sufficienti per rispondere, "
        f"rispondi esattamente: {INSUFFICIENT_MARKER}"
        if allow_escalation else ""
    )

    if len(all_extractions) > 1:
        print(f"  Sintesi finale da {len(all_extractions)} estratti...")

    slugs = ", ".join(dict.fromkeys(s for s, _ in context_parts))
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "Sei un assistente che risponde a domande da una wiki personale. "
                    "Cita le pagine con [[nome-pagina]]. "
                    f"Le pagine di riferimento sono: {slugs}. "
                    "Rispondi nella stessa lingua della domanda. "
                    + escalation_instruction
                ),
            },
            {"role": "user", "content": f"Contesto:\n{combined}\n\nDomanda: {query}"},
        ],
    )
    return response.choices[0].message.content


# ---------------------------------------------------------------------------
# Query modes
# ---------------------------------------------------------------------------

def run_fast(client, project_name: str, query: str) -> str:
    """Fast mode: entities+concepts first, escalate to sources if needed."""
    print("[fast] Caricamento indice entities/concepts...", end=" ", flush=True)
    index, slug_to_path = build_index(project_name, categories=["entities", "concepts"])
    print(f"{len(slug_to_path)} pagine")

    selected_slugs = select_pages(
        client, index, query,
        hint="Cerca tra entities e concepts. Seleziona solo pagine che contengono la risposta."
    )
    selected = [(s, slug_to_path[s]) for s in selected_slugs if s in slug_to_path]

    if selected:
        print(f"[fast] Pagine selezionate: {', '.join(s for s, _ in selected)}")
        context_parts = [(slug, load_page_fast(path)) for slug, path in selected]
        answer = answer_from_context(client, context_parts, query, allow_escalation=True)
        if answer.strip() != INSUFFICIENT_MARKER:
            return answer
        print("[fast] Info insufficienti — escalation a sources...")
    else:
        print("[fast] Nessuna pagina trovata — escalation a sources...")

    return run_extensive(client, project_name, query, escalated=True)


def run_extensive(client, project_name: str, query: str, escalated: bool = False) -> str:
    """Extensive mode: search source full texts guided by Summary+Key claims."""
    label = "[extensive]" if not escalated else "[escalation]"
    print(f"{label} Caricamento indice sources...", end=" ", flush=True)
    index, slug_to_path = build_index(project_name, categories=["sources"])
    print(f"{len(slug_to_path)} pagine")

    selected_slugs = select_pages(
        client, index, query,
        hint="Preferisci sources con valori numerici, metodologia o dettagli tecnici rilevanti."
    )
    selected = [(s, slug_to_path[s]) for s in selected_slugs if s in slug_to_path]

    if not selected:
        return "Nessuna pagina rilevante trovata nella wiki."

    print(f"{label} Sources selezionate:")
    for slug, path in selected:
        rel = path.relative_to(wiki_dir(project_name))
        tokens = len(path.read_text(encoding="utf-8")) // 4
        print(f"  → {rel} (~{tokens:,} token)")

    context_parts = [(slug, load_page_extensive(path)) for slug, path in selected]
    return answer_from_context(client, context_parts, query)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]

    if len(args) < 2:
        print("Uso: python3 tools/query.py <progetto> \"<domanda>\" [--mode fast|extensive]")
        print("  --mode fast       (default) entities/concepts prima, escalation a sources se serve")
        print("  --mode extensive  cerca direttamente nei full text delle sources")
        sys.exit(1)

    project_name = args[0]
    query = " ".join(args[1:])
    mode = "fast"
    for f in flags:
        if f.startswith("--mode="):
            mode = f.split("=", 1)[1]
        elif f == "--mode" and flags.index(f) + 1 < len(flags):
            mode = flags[flags.index(f) + 1]
    # handle "--mode extensive" as two separate args
    if "--mode" in sys.argv:
        idx = sys.argv.index("--mode")
        if idx + 1 < len(sys.argv):
            mode = sys.argv[idx + 1]

    client = get_groq_client()

    print()
    print(f"Progetto: {project_name} | Modalità: {mode} | Modello: {MODEL}")
    print("─" * 60)

    if mode == "extensive":
        answer = run_extensive(client, project_name, query)
    else:
        answer = run_fast(client, project_name, query)

    print()
    print("Risposta:")
    print("─" * 60)
    print(answer)
    print("─" * 60)


if __name__ == "__main__":
    main()
