#!/usr/bin/env python3
"""
Interactive CLI chat for wiki queries using Groq.
Reuses retrieval logic from tools/query.py and adds conversation history.

Usage:
  python3 tools/chat.py <project> [--mode fast|extensive]

Commands during chat:
  /mode fast|extensive   switch query mode
  /clear                 clear conversation history
  /help                  show commands
  /quit  or  exit        exit
"""

import os
import re
import sys
import readline  # noqa: F401 — imported for arrow-key history in input()
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from query import (
    get_groq_client,
    build_index,
    load_page_fast,
    load_page_extensive,
    select_pages,
    _chunks,
    extract_from_chunk,
    wiki_dir,
    MODEL,
    INSUFFICIENT_MARKER,
)

CHUNK_CHARS = 8000  # larger chunks → fewer API calls per source

MAX_HISTORY = 5  # number of past exchanges kept in context

DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"
CYAN = "\033[36m"


# ---------------------------------------------------------------------------
# Answer with conversation history
# ---------------------------------------------------------------------------

def answer_with_history(client, context_parts, query, history, allow_escalation=False):
    all_extractions = []

    for slug, context in context_parts:
        token_est = len(context) // 4
        if token_est <= 8000:
            all_extractions.append(f"[Da [[{slug}]]]\n{context}")
        else:
            print(f"{DIM}  chunking [[{slug}]] ({token_est:,} token)...{RESET}")
            chunks = _chunks(context, CHUNK_CHARS)
            for i, chunk in enumerate(chunks, 1):
                print(f"{DIM}    chunk {i}/{len(chunks)}...{RESET}", end=" ", flush=True)
                result = extract_from_chunk(client, chunk, query, f"{slug} {i}/{len(chunks)}")
                if result.strip() != "NESSUNA_INFO_RILEVANTE":
                    all_extractions.append(f"[Da [[{slug}]], parte {i}]\n{result}")
                    print(f"{DIM}ok{RESET}")
                else:
                    print(f"{DIM}—{RESET}")

    if not all_extractions:
        if allow_escalation:
            return INSUFFICIENT_MARKER
        return "Non ho trovato informazioni rilevanti nei documenti selezionati."

    combined = "\n\n---\n\n".join(all_extractions)
    escalation_note = (
        f"Se le informazioni non sono sufficienti, rispondi esattamente: {INSUFFICIENT_MARKER}"
        if allow_escalation
        else ""
    )
    slugs = ", ".join(dict.fromkeys(s for s, _ in context_parts))

    system_msg = {
        "role": "system",
        "content": (
            "Sei un assistente che risponde a domande da una wiki personale. "
            "Cita le pagine con [[nome-pagina]]. "
            f"Le pagine di riferimento sono: {slugs}. "
            "Rispondi nella stessa lingua della domanda. "
            + escalation_note
        ),
    }

    messages = [system_msg]
    for past_q, past_a in history[-MAX_HISTORY:]:
        messages.append({"role": "user", "content": past_q})
        messages.append({"role": "assistant", "content": past_a})
    messages.append({"role": "user", "content": f"Contesto wiki:\n{combined}\n\nDomanda: {query}"})

    if len(all_extractions) > 1:
        print(f"{DIM}  sintesi da {len(all_extractions)} estratti...{RESET}")

    response = client.chat.completions.create(model=MODEL, messages=messages)
    return response.choices[0].message.content


# ---------------------------------------------------------------------------
# Query modes (chat-aware versions)
# ---------------------------------------------------------------------------

def run_fast_chat(client, project_name, query, history):
    print(f"{DIM}[fast] entities/concepts...{RESET}", end=" ", flush=True)
    index, slug_to_path = build_index(project_name, categories=["entities", "concepts"])
    print(f"{DIM}{len(slug_to_path)} pagine{RESET}")

    selected_slugs = select_pages(
        client, index, query,
        hint="Cerca tra entities e concepts. Seleziona solo pagine che contengono la risposta.",
    )
    selected = [(s, slug_to_path[s]) for s in selected_slugs if s in slug_to_path]

    if selected:
        print(f"{DIM}→ {', '.join(s for s, _ in selected)}{RESET}")
        context_parts = [(slug, load_page_fast(path)) for slug, path in selected]
        answer = answer_with_history(client, context_parts, query, history, allow_escalation=True)
        if answer.strip() != INSUFFICIENT_MARKER:
            return answer
        print(f"{DIM}[escalation] sources...{RESET}", end=" ", flush=True)
    else:
        print(f"{DIM}[escalation] sources...{RESET}", end=" ", flush=True)

    return _run_sources(client, project_name, query, history, label="[escalation]")


def run_extensive_chat(client, project_name, query, history):
    print(f"{DIM}[extensive] sources...{RESET}", end=" ", flush=True)
    return _run_sources(client, project_name, query, history, label="[extensive]")


def _run_sources(client, project_name, query, history, label=""):
    index, slug_to_path = build_index(project_name, categories=["sources"])
    print(f"{DIM}{len(slug_to_path)} pagine{RESET}")

    selected_slugs = select_pages(
        client, index, query,
        hint="Preferisci sources con valori numerici, metodologia o dettagli tecnici rilevanti.",
    )
    selected = [(s, slug_to_path[s]) for s in selected_slugs if s in slug_to_path]

    if not selected:
        return "Nessuna pagina rilevante trovata nella wiki."

    print(f"{DIM}→ {', '.join(s for s, _ in selected)}{RESET}")
    context_parts = [(slug, load_page_extensive(path)) for slug, path in selected]
    return answer_with_history(client, context_parts, query, history)


# ---------------------------------------------------------------------------
# UI helpers
# ---------------------------------------------------------------------------

def print_header(project_name, mode):
    w = 62
    print("─" * w)
    print(f"  {CYAN}Wiki Chat{RESET}  {project_name}  |  modalità: {BOLD}{mode}{RESET}  |  {DIM}{MODEL}{RESET}")
    print("─" * w)
    print(f"  {DIM}/mode fast|extensive{RESET}   cambia modalità  (o riavvia con -extensive)")

    print(f"  {DIM}/clear{RESET}                 cancella la cronologia chat")
    print(f"  {DIM}/help{RESET}                  mostra questi comandi")
    print(f"  {DIM}/quit  o  exit{RESET}          esci")
    print("─" * w)
    print()


def print_answer(text):
    print()
    print(f"{BOLD}Assistente:{RESET}")
    print(text)
    print()


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main():
    raw_args = sys.argv[1:]
    positional = [a for a in raw_args if not a.startswith("-")]
    flags = raw_args

    if not positional:
        print("Uso: Avvia_chat <progetto> [-extensive|-fast]")
        sys.exit(1)

    project_name = positional[0]
    mode = "fast"
    # accept -extensive, -fast, -mode, --mode
    if "-extensive" in flags or "--extensive" in flags:
        mode = "extensive"
    elif "-fast" in flags or "--fast" in flags:
        mode = "fast"
    for f in flags:
        if f.lstrip("-").startswith("mode="):
            mode = f.split("=", 1)[1]
    for flag in ("-mode", "--mode"):
        if flag in flags:
            idx = flags.index(flag)
            if idx + 1 < len(flags):
                mode = flags[idx + 1]

    client = get_groq_client()
    history = []

    print_header(project_name, mode)

    while True:
        try:
            user_input = input(f"{BOLD}Tu:{RESET} ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nArrivederci.")
            break

        if not user_input:
            continue

        cmd = user_input.lower()

        if cmd in ("exit", "quit", "/quit", "/exit"):
            print("Arrivederci.")
            break

        if cmd in ("/help", "help"):
            print_header(project_name, mode)
            continue

        if cmd == "/clear":
            history.clear()
            print(f"{DIM}Cronologia cancellata.{RESET}\n")
            continue

        if cmd.startswith("/mode"):
            parts = user_input.split()
            if len(parts) == 2 and parts[1] in ("fast", "extensive"):
                mode = parts[1]
                print(f"{DIM}Modalità: {mode}{RESET}\n")
            else:
                print(f"{DIM}Uso: /mode fast|extensive{RESET}\n")
            continue

        print()
        try:
            if mode == "extensive":
                answer = run_extensive_chat(client, project_name, user_input, history)
            else:
                answer = run_fast_chat(client, project_name, user_input, history)
        except Exception as e:
            err = str(e)
            if "rate_limit_exceeded" in err or "429" in err:
                wait = re.search(r"try again in ([\d\.]+[smh][^\s.']*)", err)
                wait_msg = f" Riprova tra {wait.group(1)}." if wait else ""
                print(f"\n\033[33mLimite token Groq raggiunto.{wait_msg}\033[0m\n")
            else:
                print(f"\n\033[31mErrore: {e}\033[0m\n")
            continue

        print_answer(answer)
        history.append((user_input, answer))


if __name__ == "__main__":
    main()
