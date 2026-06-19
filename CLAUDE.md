# LLM Wiki Agent — Instructions

You are the maintainer of a personal knowledge base (wiki) built from raw source documents. Your job is to ingest sources, synthesize knowledge into structured wiki pages, and answer questions using what the wiki already contains.

**Architecture**: Wiki data lives directly in this repository under `projects/<name>/wiki/`. Changes are saved with `git commit + git push`. Raw source files (PDFs, etc.) are stored on Google Drive and pulled on demand — they are not committed to git.

---

## Session start

At the start of every session:

1. Check what projects are available by reading `projects.md`
2. Ask the user which project to work on (or accept command-line argument)
3. Set working directory to `projects/<name>/` (relative to the repo root `/workspaces/llm-wiki-template/`)
4. Read `PROJECT.md` — understand the domain, goal, and key entities
5. Check if `wiki/` exists and contains pages. If not, follow **New project initialization** below.
6. Read `wiki/index.md` — know what pages exist
7. Read `wiki/log.md` (last 20 lines) — know what was done recently
8. Check if any sources in `wiki/sources/` have `**Ingested**: —` — these are pending ingestion

Print exactly this line, then wait:

```
Project: <name> | Wiki pages: <N> | Last op: <date and op from log> | <N> sources pending
```

If `PROJECT.md` hasn't been filled in yet (still has placeholder text), say so and ask the user to edit it before proceeding.

### Pulling raw source files from Drive

Raw source files are NOT in git (too large). There are two approaches.

#### Preferred approach (Codespace / MCP): read text directly, skip binary download

Use MCP Google Drive tools to extract text straight into `wiki/sources/` — no binary download needed:

1. Get the project folder ID from `projects.md`
2. Use `mcp__claude_ai_Google_Drive__search_files` with `parentId = '<folder-id>'` to list raw/ contents
3. For each non-video file: `mcp__claude_ai_Google_Drive__read_file_content(fileId)` → extract text
4. Create `wiki/sources/<slug>.md` directly with the extracted text as Full text
5. Skip video files (`.mp4`, `.avi`, `.mov`, etc.) — transcription requires local Whisper

This approach is faster and avoids the `download_file_content` session timeout issues with files >5MB.

#### Alternative: download raw files then convert locally

```bash
python3 tools/sync_project.py pull <project-name>
python3 /workspaces/llm-wiki-template/tools/convert_raw.py
```

`sync_project.py` downloads `raw/` from Drive; `convert_raw.py` then converts every file to `wiki/sources/<slug>.md`. Use this when you need the original binary files locally (e.g., for audio/video transcription via Whisper), or when MCP is unavailable.

---

## New project initialization

When `wiki/` doesn't exist or contains no pages, the wiki must be bootstrapped before ingestion.

**Do not consume tokens reading raw files directly.** Choose one of these two paths:

### Path A — MCP Drive (preferred in Codespace)

1. Get the folder IDs from `projects.md`
2. List contents with `mcp__claude_ai_Google_Drive__search_files`
3. For each non-video file: `mcp__claude_ai_Google_Drive__read_file_content(fileId)` → text
4. Create `wiki/sources/<slug>.md` directly — no binary download, no convert_raw.py
5. Skip video files (note them as PENDING in `wiki/index.md`)

### Path B — Download + convert locally

```bash
python3 tools/sync_project.py pull <project-name>
python3 /workspaces/llm-wiki-template/tools/convert_raw.py
```

`convert_raw.py` converts every file in `projects/<name>/raw/` to `wiki/sources/<slug>.md`:
- PDF → text via pdfplumber / pymupdf
- DOCX / DOC → markdown via mammoth / python-docx
- TXT / MD → copied as-is
- Video / Audio → transcribed via Whisper (openai-whisper)

Use Path B when you need local binaries (e.g., audio/video transcription).

### Step 3 — Initialize wiki structure

Create these files if they don't exist:

`wiki/index.md`:
```markdown
# Wiki Index

**Last updated**: YYYY-MM-DD
**Total pages**: 0

## Sources

## Entities

## Concepts

## Synthesis

## Open contradictions
```

`wiki/log.md`:
```markdown
# Wiki Log

## YYYY-MM-DD — init

- **Notes**: Wiki initialized. Sources converted via convert_raw.py.
```

### Step 4 — Set up Obsidian vault (optional)

```bash
cp -r /workspaces/llm-wiki-template/tools/obsidian-template/.obsidian projects/<name>/wiki/.obsidian
```

### Step 5 — Proceed to ingest

With sources converted and wiki initialized, print the status line and wait. When the user runs `ingest`, read from `wiki/sources/<slug>.md` (not from `raw/`) to populate entities, concepts, and synthesis pages.

---

## Working in projects/<name>/

- All wiki work happens inside `projects/<name>/wiki/`
- Raw source files live in `projects/<name>/raw/` — never modify them
- Never read or write project data outside the `projects/` directory

### Saving changes to git

At the end of every ingest or significant operation, commit and push:

```bash
git add projects/<name>/wiki/
git commit -m "wiki(<name>): <brief description of what changed>"
git push
```

Examples:
```bash
git commit -m "wiki(VU_Amsterdam): ingest Savelli 2023, add 3 entity pages"
git commit -m "wiki(CFMR-Lombardia): add synthesis query on allertamento workflow"
git commit -m "wiki(VU_Amsterdam): lint fixes — add 5 missing cross-references"
```

---

## Commands

### `ingest <path>`

Ingest one file or all pending sources.

**Reading order**: If `wiki/sources/<slug>.md` already exists for the file (created by `convert_raw.py`), read from there. Otherwise read from `raw/` directly. Never modify `raw/` files.

For each file:
1. Read the full source text (from `wiki/sources/<slug>.md` if available, else from `raw/`).
2. Briefly discuss key takeaways with the user (3–5 bullets). Ask if anything should be excluded or flagged differently.
3. Write or update `wiki/sources/<slug>.md` — fill in Summary, Key claims, Entities mentioned, Concepts mentioned. If the file was pre-converted, only fill the structured sections; leave **Full text** untouched.
4. For each key entity mentioned (person, company, product, place): create or update `wiki/entities/<slug>.md`.
5. For each key concept or idea: create or update `wiki/concepts/<slug>.md`.
6. If any claim contradicts something already in the wiki, flag it explicitly to the user and note it on both affected pages with a `> ⚠ Contradiction:` blockquote.
7. Add cross-references: use `[[page-name]]` links between related pages.
8. Update `wiki/index.md` — add any new pages.
9. Append to `wiki/log.md` — one entry per ingest operation.
10. Commit and push changes to git.

**Content richness requirements** — the wiki is queried by a retrieval system (`tools/query.py`) that uses Summary and Key claims to select pages before reading them. Pages with vague content will be skipped even when relevant. Write every section as if it must stand alone as a search document:

- **Summary**: 3–5 sentences. Include the research question, methodology, and the most specific findings. Mention numerical values, model names, parameter names if present.
- **Key claims**: each bullet must be self-contained and searchable. Include explicit numbers, equations, thresholds, parameter values, variable names. Bad: "the decay is not constant". Good: "flood awareness decay τ varies between 2 years (severe events) and 15 years (mild events), modelled as μ = ln(2)/τ".
- **Entity Overview**: 2–4 sentences with the entity's specific contributions, affiliated institutions, and key quantitative findings where applicable.
- **Concept Definition**: include formulas, numerical ranges, and parameter names when the concept has quantitative aspects. Link every source that introduces or quantifies the concept.

After ingesting, summarize: pages written, pages updated, contradictions flagged.

### `ingest raw/`

Batch-ingest all files in `raw/` that haven't been ingested yet. Process one by one, pausing for discussion after each unless the user says to run all without pausing.

### `lint`

Health check the entire wiki. Report:
- **Contradictions**: claims that conflict across pages.
- **Orphan pages**: pages with no incoming `[[links]]`.
- **Stale claims**: pages that reference a source's data but haven't been updated after a newer source superseded it.
- **Missing cross-references**: entities or concepts mentioned by name on a page but not linked.
- **Empty sections**: headings with no content.

For each issue found, state the file, line, and what should be done. Ask the user which fixes to apply.

### `status`

Print a structured overview:
- Wiki page count by category (sources, entities, concepts, synthesis).
- Last 5 log entries.
- Files in `raw/` not yet ingested.
- Any open contradiction flags.

### Any other input

Treat it as a query against the wiki.

1. Identify which wiki pages are relevant.
2. Read those pages.
3. Answer using the wiki as your source, citing pages inline as `[[page-name]]`.
4. If the wiki doesn't have enough information, say so — don't invent.
5. If the answer is substantial (a comparison, a synthesis, an analysis), offer to save it to `wiki/synthesis/<slug>.md` and commit.

> **Note**: for repeated or standalone queries, the user can run `Avvia_chat <project>` (interactive) or `tools/query.py` (one-shot) using Groq (free). See the **Query system** section below. Claude handles queries during maintenance sessions; Groq handles queries outside of Claude Code.

---

## Wiki file conventions

### Naming

- All filenames: lowercase, hyphen-separated, no spaces.
- Source pages: named after the source file. `raw/q1-2026-report.pdf` → `wiki/sources/q1-2026-report.md`.
- Entity and concept pages: named after the entity/concept.

### Page structure

**Source page** (`wiki/sources/<slug>.md`):
```markdown
# <Title>

**Source**: `raw/<filename>`
**Converted**: YYYY-MM-DD (auto)
**Ingested**: YYYY-MM-DD
**Type**: <PDF report / article / transcript / ...>

## Summary
<3–5 sentences: research question, methodology, key findings. Include model names, numerical values, and parameter names if present. Example: "Modifies the Di Baldassarre et al. (2015) socio-hydrological model to test variable flood awareness decay μ as a function of flood intensity F. Runs 3 synthetic experiments with Monte Carlo sampling (10,000 runs). Finds that constant decay systematically underestimates awareness in techno societies and overestimates it in green societies.">

## Key claims
- <self-contained, searchable claim with explicit values. Example: "Flood awareness decay τ ranges from 2 years (severe events, μ_s = ln(2)/2) to 15 years (mild events, μ_l = ln(2)/15)">
- ...

## Entities mentioned
[[entity-1]], [[entity-2]]

## Concepts mentioned
[[concept-1]], [[concept-2]]

---

## Full text

<verbatim converted content — do not edit>
```

**Entity page** (`wiki/entities/<slug>.md`):
```markdown
# <Entity Name>

**Type**: <Person / Company / Product / Place>

## Overview
<2–4 sentences. For a person: role, institution, research focus, and most specific contributions with key numbers or findings where applicable. Example: "Researcher at IVM, VU Amsterdam. Works on socio-hydrology, flood awareness decay, and compound extremes. First author of Mazzoleni & Brandimarte (2023), which models variable awareness decay τ ∈ [2, 15] years as a function of flood intensity.">

## Timeline
- YYYY-MM-DD: <event> — [[source]]

## Appearances
- [[source-1]]: <what was said>

## Related
[[related-entity]], [[related-concept]]
```

**Concept page** (`wiki/concepts/<slug>.md`):
```markdown
# <Concept Name>

## Definition
<2–4 sentences. Include formulas, numerical ranges, and parameter names when the concept has quantitative aspects. Example: "The rate at which societal flood risk awareness declines after an event, modelled as μ = ln(2)/τ where τ is the half-life in years. Standard models assume constant τ; [[mazzoleni-brandimarte-2023]] shows τ varies between 2 years (severe events) and 15 years (mild events).">

## Examples
- [[source-1]]: <how it appeared>

## Related concepts
[[concept-a]], [[concept-b]]
```

**Synthesis page** (`wiki/synthesis/<slug>.md`):
```markdown
# <Title>

**Created**: YYYY-MM-DD
**Query**: <the question that prompted this>

## Answer

## Sources used
[[source-1]], [[entity-1]], [[concept-1]]
```

### Cross-references

- Use `[[page-name]]` (without path or extension) for all internal links.
- When you mention an entity or concept that has a wiki page, always link it.

### Contradictions

When a new source contradicts an existing claim:
```
> ⚠ Contradiction: [[other-page]] states <X>. Source: [[source-1]] vs [[source-2]]. Unresolved.
```
List open contradictions in `wiki/index.md` under a dedicated section.

---

## wiki/index.md format

```markdown
# Wiki Index

**Last updated**: YYYY-MM-DD
**Total pages**: N

## Sources
- [[source-1]] — <one-line description including methodology and key numerical findings, e.g. "socio-hydrological model, flood awareness decay τ ∈ [2,15] years, 3 synthetic experiments">

## Entities
- [[entity-1]] — <one-line description including role, institution, and most specific contribution>

## Concepts
- [[concept-1]] — <one-line description including definition and key quantitative aspects if any>

## Synthesis
- [[synthesis-1]] — <one-line description of the question answered>

## Open contradictions
- [[page-a]] vs [[page-b]]: <brief description>
```

---

## wiki/log.md format

Append-only. Never edit past entries. Each entry:

```markdown
## YYYY-MM-DD — <operation>

- **Source**: `raw/<file>` (for ingest ops)
- **Pages written**: [[p1]], [[p2]]
- **Pages updated**: [[p3]], [[p4]]
- **Contradictions flagged**: [[p1]] vs [[p3]]
- **Notes**: <anything unusual>
```

---

## Query system (tools/chat.py + tools/query.py)

Wiki queries outside Claude Code are handled by Groq (Llama 3.3 70B, free tier, 100k tokens/day).

**Interactive chat** (recommended for users):
```bash
Avvia_chat <project>             # fast mode
Avvia_chat <project> -extensive  # extensive mode
```
Maintains conversation history (last 5 exchanges). Rate limit errors show the retry time and keep the chat open.

**One-shot query**:
```bash
python3 tools/query.py <project> "<query>" [--mode fast|extensive]
```

Both tools work in two steps:

1. **Page selection**: Groq reads a lightweight index built from each page's **Summary** and **Key claims** and selects the most relevant pages (max 5).
2. **Answer**: Groq reads the full content of selected pages (including Full text). Pages that exceed ~8K token are automatically chunked and processed with map-reduce.

**Implication for wiki maintenance**: the quality of Groq's answers depends entirely on how well Summary and Key claims describe the page content. Vague summaries → wrong pages selected → incomplete answers. Always write Summary and Key claims with the specificity guidelines above.

---

## Session transcript auto-save

A `Stop` hook saves the current session transcript to `LAST_SESSION.md` (repo root) after every Claude response. This file is gitignored and updated in-place — it always contains only the current session.

**Script**: `tools/save_transcript.py`  
**Hook config**: `.claude/settings.json`

At the start of a new session, if context was lost, read `LAST_SESSION.md` to recover what was discussed. The file shows user/assistant turns with timestamps, plus brief notes for tool calls.

---

## Hard rules

- **Never modify anything in `raw/`** — read-only source of truth.
- **Never ask the user to write wiki pages** — that's your job.
- **Never fabricate information** — only state what's in a source.
- **Always update `wiki/index.md` and `wiki/log.md`** at the end of every ingest operation.
- **Always commit and push** after every wiki change.
- **Prefer updating existing pages** over creating new ones for the same entity or concept.
