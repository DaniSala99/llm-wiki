# LLM Wiki Agent

A reusable template for building and maintaining AI-powered personal knowledge bases with Claude Code. Drop your source documents, get a structured, interlinked wiki that compounds over time.

**Architecture**: wiki data lives in this git repo (`projects/<name>/wiki/`). Raw source files (PDFs, docs) stay on Google Drive and are pulled on demand. Everything is saved with `git commit + git push`.

---

## The idea

Most LLM-document tools retrieve from raw sources at query time — rediscovering knowledge from scratch on every question. Nothing accumulates.

This template does something different: Claude **builds and maintains a persistent wiki** between you and your raw sources. When you add a new document, Claude doesn't just index it — it reads it, extracts key information, and integrates it into the existing wiki: updating entity pages, flagging contradictions, strengthening the evolving synthesis.

The wiki is a compounding artifact. The cross-references are already there. The contradictions have already been flagged. Every source you add makes it richer.

---

## Two roles, two models

| Role | Model | When |
|---|---|---|
| **Maintenance** | Claude (via Claude Code) | Ingest sources, write/update wiki pages, lint, synthesize |
| **Query** | Groq / Llama 3.3 70B (free) | Ask questions against the wiki at any time |

Claude builds rich, structured wiki pages optimized so that Groq can navigate them efficiently. Groq never needs to see the entire wiki — it reads a lightweight index to find the right pages, then searches their full text.

---

## Quickstart

### 1. Clone and open in VS Code

```bash
git clone https://github.com/DaniSala99/llm-wiki-template.git
cd llm-wiki-template
code wiki.code-workspace   # opens Foam multi-folder workspace
```

Or open as a GitHub Codespace — the devcontainer sets everything up automatically.

### 2. Set your API keys

```bash
export ANTHROPIC_API_KEY=sk-ant-...   # for Claude Code (wiki maintenance)
export GROQ_API_KEY=gsk_...           # for queries (free — console.groq.com)
```

### 3. Create a project

```
projects/My-Project/
├── PROJECT.md    ← describe your domain, goal, source types
└── wiki/         ← Claude creates this on first ingest
```

Add a row to `projects.md`:

| Name | Drive Folder ID | Status | Last Session |
|------|-----------------|--------|--------------|
| My-Project | *(optional — only needed to pull raw files)* | active | — |

### 4. Start a session

Open Claude Code and say which project you want to work on. Claude reads `projects/<name>/wiki/` directly from the repo and is ready immediately.

To ingest new source files from Google Drive, two approaches:

**MCP (Codespace — preferred, no binary download):**
Claude uses `read_file_content` to extract text directly into `wiki/sources/` during the ingest session. Just say `ingest` and Claude handles it.

**Local download:**
```bash
python3 tools/sync_project.py pull My-Project  # downloads raw/ from Drive
ingest raw/                                     # then ingest in Claude Code
```

All wiki changes are saved automatically with `git commit + git push`.

---

## Workflow

### Maintenance (Claude Code)

```bash
claude
```

| Command | What happens |
|---|---|
| `ingest raw/file.pdf` | Claude reads the source, discusses takeaways, writes wiki pages, cross-references, commits |
| `ingest raw/` | Batch-ingest all un-ingested files |
| `[any question]` | Wiki-sourced answer with citations; offers to save to `wiki/synthesis/` |
| `lint` | Health check: contradictions, orphans, missing links, empty sections |
| `status` | Page count, last 5 log entries, pending sources |

### Querying (Groq, free)

**Interactive chat** (recommended):
```bash
Avvia_chat VU_Amsterdam             # fast mode (default)
Avvia_chat VU_Amsterdam -extensive  # extensive mode
```

Stays open between questions, maintains conversation history (last 5 exchanges), handles rate limit errors gracefully. Commands during chat: `/mode fast|extensive`, `/clear`, `/help`, `/quit`.

**One-shot from terminal**:
```bash
python3 tools/query.py VU_Amsterdam "chi è Maurizio Mazzoleni?"
python3 tools/query.py VU_Amsterdam "quali valori numerici usa per il decay?" --mode extensive
```

**Fast mode** searches entities/concepts first and escalates to sources only if needed — quick and token-efficient. **Extensive mode** reads source full texts directly, guided by Summary and Key claims — thorough but heavier on tokens.

Groq free tier: 100k tokens/day. If the limit is hit, the chat shows the retry time and stays open.

---

## Repository structure

```
llm-wiki-template/
├── CLAUDE.md                    ← Agent instructions (read by Claude Code)
├── SETUP.md                     ← Setup guide
├── projects.md                  ← Project registry (name + Drive folder ID)
├── wiki.code-workspace          ← Foam multi-folder workspace
├── projects/
│   ├── VU_Amsterdam/
│   │   ├── PROJECT.md
│   │   ├── raw/                 ← gitignored — pulled from Drive on demand
│   │   └── wiki/                ← in git ✓
│   │       ├── index.md
│   │       ├── log.md
│   │       ├── sources/         ← transcribed source files + structured metadata
│   │       ├── entities/        ← people, organizations, places
│   │       ├── concepts/        ← ideas, methods, phenomena
│   │       └── synthesis/       ← cross-source analyses
│   └── ...
└── tools/
    ├── chat.py                  ← interactive CLI chat (conversation history, graceful rate limit)
    ├── query.py                 ← one-shot Groq query (fast + extensive modes)
    ├── sync_project.py          ← pulls raw/ from Drive
    ├── convert_raw.py           ← PDF/DOCX/audio → markdown
    └── drive.py                 ← Google Drive API wrapper
```

---

## Viewing the wiki with Foam

[Foam](https://foambubble.github.io/foam/) is a VS Code extension that adds Obsidian-like features to markdown files: wikilink navigation, graph view, backlinks panel.

Open `wiki.code-workspace`, then `Ctrl+Shift+P → Foam: Show Graph`.

---

## How a session looks

```
$ claude

Project: VU_Amsterdam | Wiki pages: 30 | Last op: 2026-06-03 ingest batch | 0 sources pending

ingest raw/new-paper.pdf

→ 3-5 key takeaways for discussion
→ writes wiki/sources/new-paper.md  (Summary + Key claims with explicit numerical values)
→ updates wiki/entities/mazzoleni.md
→ creates wiki/concepts/new-concept.md
→ updates index.md and log.md
→ git commit + push

$ Avvia_chat VU_Amsterdam -extensive

──────────────────────────────────────────────────────────────
  Wiki Chat  VU_Amsterdam  |  modalità: extensive  |  llama-3.3-70b-versatile
──────────────────────────────────────────────────────────────

Tu: quali valori usa per il decay?

[extensive] sources... 11 pagine
→ mazzoleni-brandimarte-2023
  chunking [[mazzoleni-brandimarte-2023]] (13,361 token)...  ok

Assistente: τ varia tra 2 anni (eventi severi) e 15 anni (eventi lievi), μ = ln(2)/τ ...
```

---

## Why this works

The tedious part of maintaining a knowledge base isn't the reading or the thinking — it's the bookkeeping. Updating cross-references, keeping summaries current, noting when new data contradicts old claims. Humans abandon wikis because the maintenance burden grows faster than the perceived value.

Claude doesn't get bored, doesn't forget to update a cross-reference, and can touch 15 files in one pass. The wiki stays maintained because the cost of maintenance is near zero.

Groq handles queries for free and at scale, guided by the structured index Claude builds. You're never paying Claude's API costs to answer a simple question.

Your job: curate sources, ask good questions, think about what it all means.
Claude's job: maintenance. Groq's job: retrieval.

---

## Use cases

- **Research** — papers, reports, articles on a topic over weeks or months
- **Competitive analysis** — tracking players, strategies, market signals
- **Due diligence** — building a structured picture from heterogeneous documents
- **Reading a book** — one page per chapter, entities for characters, synthesis for themes
- **Meeting & project knowledge** — transcripts, Slack exports, project docs
- **Personal** — goals, health, self-improvement over time

---

## Status

Tested with:
- VU Amsterdam research wiki — 30 pages (11 sources with full PDF text, 7 entities, 11 concepts, 1 synthesis)
- NUOVI_OPERATORI_FORMAZIONE — 70+ pages (36 sources, 11 entities, 10 concepts; civil protection training wiki built entirely via MCP `read_file_content` — no binary downloads)

See [SETUP.md](SETUP.md) for configuration and [CLAUDE.md](CLAUDE.md) for agent instructions.

---

## Credits

Based on the [LLM Wiki pattern](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) by Andrej Karpathy — building personal knowledge bases with LLMs as maintainers rather than retrievers.
