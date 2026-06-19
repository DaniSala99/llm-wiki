# LLM Wiki Projects

Wiki data lives in `projects/<name>/wiki/` in this repo.
Raw source files (PDFs, etc.) live on Google Drive and are pulled on demand.

| Name | Drive Folder ID | Status | Last Session |
|------|-----------------|--------|--------------|
| My-Project | *(Drive folder ID — only needed to pull raw files from Drive)* | active | — |

## Google Drive root
- **Your-Drive-Folder**: *(paste your Drive folder ID here)*

## Usage
```bash
# Pull raw source files from Drive when needed for ingestion
python3 tools/sync_project.py pull My-Project

# Wiki changes are saved directly to git
git add projects/My-Project/wiki/
git commit -m "wiki(My-Project): ingest new source"
git push
```
