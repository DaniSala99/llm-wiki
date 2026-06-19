# Setup Guide — LLM Wiki

---

## Prerequisites

- **VS Code** — [code.visualstudio.com](https://code.visualstudio.com)
- **Claude Code** — [claude.com/claude-code](https://claude.com/claude-code)
- **Python 3.10+**
- **Git**
- **Anthropic API key** — for Claude Code (wiki maintenance)
- **Groq API key** — for `tools/query.py` (free — [console.groq.com](https://console.groq.com))

---

## Option A: GitHub Codespace (recommended — zero setup)

1. Open the repo on GitHub → click **Code → Codespaces → Create codespace**
2. The devcontainer installs Python, Claude Code, Foam, and all dependencies automatically
3. Connect VS Code desktop to the Codespace: `Ctrl+Shift+P → Connect to Codespace`
4. Set your API keys:
   ```bash
   export ANTHROPIC_API_KEY=sk-ant-...
   export GROQ_API_KEY=gsk_...
   ```
5. Open the wiki workspace: `code wiki.code-workspace`
6. Start Claude Code: `claude`

---

## Option B: Local install

### 1. Clone the repo

```bash
git clone https://github.com/DaniSala99/llm-wiki-template.git
cd llm-wiki-template
```

### 2. Install Python dependencies

```bash
pip install groq google-api-python-client google-auth
```

For source file conversion (PDF/DOCX/audio):
```bash
pip install pdfplumber pymupdf mammoth python-docx
```

### 3. Set your API keys

```bash
export ANTHROPIC_API_KEY=sk-ant-...   # Claude Code — wiki maintenance
export GROQ_API_KEY=gsk_...           # Groq — free queries (console.groq.com)
```

To make them permanent, add the exports to your `~/.bashrc` or `~/.zshrc`.

### 4. Install VS Code extensions

Open the repo in VS Code — it will prompt to install the recommended extensions:
- **Foam** (`foam.foam-vscode`) — wiki graph, wikilinks, backlinks
- **Markdown All in One** (`yzhang.markdown-all-in-one`)

Or install manually: `Ctrl+Shift+P → Extensions: Install Extensions` → search "Foam".

### 5. Open the Foam workspace

```bash
code wiki.code-workspace
```

---

## Creating a new project

### 1. Create the project folder

```bash
mkdir -p projects/My-Project/wiki
```

Create `projects/My-Project/PROJECT.md`:
```markdown
# My Project

## Domain
What field/topic is this knowledge base about?

## Goal
What are you trying to achieve?

## Source Types
What kinds of documents will you be adding?
```

### 2. Register in projects.md

Add a row to `projects.md`:

| Name | Drive Folder ID | Status | Last Session |
|------|-----------------|--------|--------------|
| My-Project | *(Drive folder ID — only needed to pull raw files)* | active | — |

### 3. Add to wiki.code-workspace (optional)

Add your project wiki as a folder in `wiki.code-workspace`:
```json
{ "name": "My-Project", "path": "projects/My-Project/wiki" }
```

### 4. Commit and push

```bash
git add projects/My-Project/
git commit -m "Add My-Project"
git push
```

---

## Pulling raw source files from Google Drive

Raw source files (PDFs, PPTX, etc.) are stored on Google Drive and are **not committed to git**. There are two ways to bring them into the wiki.

### Set up Google Drive authentication

**In Codespace** — authorize Claude Code MCP:
```
/mcp
```
Select **"claude.ai Google Drive"** and authorize.

**Locally** — authorize via your Google account:
```bash
python3 tools/oauth_login.py
```

### Option 1: MCP read_file_content (Codespace — preferred)

During a Claude Code session, Claude uses `mcp__claude_ai_Google_Drive__read_file_content` to extract text from each Drive file and writes it directly to `wiki/sources/<slug>.md` — **no binary download, no convert_raw.py needed**. Video files are skipped (listed as PENDING).

This is the recommended approach in Codespace: faster, avoids large binary transfers, and works without sync_project.py.

### Option 2: Download raw files locally

```bash
python3 tools/sync_project.py pull My-Project
```

Downloads `raw/` and `PROJECT.md` from the Drive folder into `projects/My-Project/raw/`. Then run `convert_raw.py` to convert to `wiki/sources/`. Use this when you need the original binary files locally (e.g., for audio/video transcription with Whisper).

---

## Wiki maintenance (Claude Code)

```bash
claude
```

Claude reads `projects/<name>/wiki/` directly from the repo. No pull needed if the wiki already exists.

```
ingest raw/file.pdf     # ingest a single file
ingest raw/             # batch-ingest all pending files
lint                    # find contradictions, orphan pages, missing links
status                  # overview of pages, pending sources, recent ops
```

All wiki changes are committed and pushed to git automatically at the end of each operation.

---

## Querying the wiki (Groq, free)

### Interactive chat (recommended)

```bash
Avvia_chat My-Project             # fast mode (default)
Avvia_chat My-Project -extensive  # extensive mode
```

Stays open between questions and maintains conversation history. Commands during chat: `/mode fast|extensive`, `/clear`, `/help`, `/quit`.

The `Avvia_chat` command requires a one-time setup (already done in Codespace):
```bash
sudo tee /usr/local/bin/Avvia_chat > /dev/null << 'EOF'
#!/usr/bin/env bash
exec python3 /workspaces/llm-wiki-template/tools/chat.py "$@"
EOF
sudo chmod +x /usr/local/bin/Avvia_chat
```

### One-shot query

```bash
python3 tools/query.py My-Project "chi è X?"
python3 tools/query.py My-Project "quali valori numerici usa per Y?" --mode extensive
```

**Fast** is quick — good for factual questions about entities or concepts.
**Extensive** is thorough — searches original source texts, chunks large files automatically.

### API key persistence

To avoid setting `GROQ_API_KEY` every session, save it permanently:
```bash
echo 'export GROQ_API_KEY="gsk_..."' >> ~/.bashrc
echo "gsk_..." > ~/.groq_api_key && chmod 600 ~/.groq_api_key
```

`query.py` reads `~/.groq_api_key` as fallback if the env var is not set.

Groq free tier: **100k tokens/day**. If the limit is hit, the chat shows the retry time and stays open instead of crashing.

---

## Using Foam (graph view)

Open `wiki.code-workspace` in VS Code. Then:

- **Graph view**: `Ctrl+Shift+P → Foam: Show Graph`
- **Backlinks**: open a wiki page → panel appears at bottom right
- **Navigate links**: `Ctrl+Click` on a `[[wikilink]]` to follow it

---

## Troubleshooting

**Foam commands not found in palette**
Make sure you opened `wiki.code-workspace` (File → Open Workspace from File), not just a folder. Foam only activates inside a `.code-workspace`.

**`GROQ_API_KEY` not set**
```bash
export GROQ_API_KEY=gsk_...
```
Get a free key at [console.groq.com](https://console.groq.com) → API Keys → Create API Key. To persist it permanently, see **API key persistence** above.

**Groq rate limit (100k tokens/day exceeded)**
The chat shows `Limite token Groq raggiunto. Riprova tra Xm.` and stays open. Wait the indicated time, then continue.

**`413 Request Too Large` from Groq**
This is handled automatically — large source files are chunked and processed with map-reduce. If it still fails, the file may be unusually large; try `--mode fast` first.

**"Google Drive authentication failed"**
Re-run `/mcp` in Claude Code and re-authorize.

**"No module named 'groq'"**
```bash
pip install groq --break-system-packages
```

**Foam graph is empty**
Make sure `wiki.code-workspace` is open (not just the folder). The graph only shows files in the workspace folders.

---

## Getting help

- `README.md` — workflow overview
- `CLAUDE.md` — detailed agent instructions (read by Claude Code)
- Issues: [github.com/DaniSala99/llm-wiki-template/issues](https://github.com/DaniSala99/llm-wiki-template/issues)
