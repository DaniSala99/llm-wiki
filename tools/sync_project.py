#!/usr/bin/env python3
"""
Pull raw source files for an LLM Wiki project from Google Drive.

Wiki data lives in projects/<name>/wiki/ in the git repo — do not pull it.
Only raw/ (source PDFs, docs, etc.) and PROJECT.md are downloaded from Drive.

Usage:
  python3 tools/sync_project.py pull <project-name>
"""

import sys
import json
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent))

PROJECT_FILE = Path(__file__).parent.parent / "projects.md"
REPO_ROOT = Path(__file__).parent.parent


# ---------------------------------------------------------------------------
# projects.md helpers
# ---------------------------------------------------------------------------

def _parse_project(project_name: str) -> dict:
    """Return {"folder_id": ...} for a project, or {}."""
    try:
        for line in PROJECT_FILE.read_text().split("\n"):
            if project_name not in line or "|" not in line or "---" in line:
                continue
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 3 and parts[1] == project_name:
                return {"folder_id": parts[2]}
    except Exception as e:
        print(f"✗ Error reading projects.md: {e}")
    return {}


# ---------------------------------------------------------------------------
# recursive folder downloader
# ---------------------------------------------------------------------------

def _download_folder_recursive(client, folder_id: str, local_dir: Path,
                                rel_prefix: str) -> int:
    """Download all files in a Drive folder recursively. Returns file count."""
    local_dir.mkdir(parents=True, exist_ok=True)
    count = 0

    for item in client.list_files(folder_id):
        name = item["name"]
        item_id = item["id"]
        rel_key = f"{rel_prefix}/{name}"

        if item.get("is_folder"):
            count += _download_folder_recursive(
                client, item_id, local_dir / name, rel_key
            )
        else:
            local_path = local_dir / name
            print(f"   ⬇  {rel_key}...")
            if client.download_file(item_id, local_path):
                count += 1
            else:
                print(f"      ✗ failed")

    return count


# ---------------------------------------------------------------------------
# pull
# ---------------------------------------------------------------------------

def pull_project(project_name: str) -> bool:
    info = _parse_project(project_name)
    if not info:
        print(f"✗ Project '{project_name}' not found in projects.md")
        return False

    folder_id = info["folder_id"]
    project_dir = REPO_ROOT / "projects" / project_name

    from drive import get_client
    client = get_client()
    if not client:
        return False

    project_dir.mkdir(parents=True, exist_ok=True)
    print(f"📥 Pulling raw/ for {project_name} from Drive folder {folder_id}...")

    total = 0
    for item in client.list_files(folder_id):
        name = item["name"]
        item_id = item["id"]

        if item.get("is_folder") and name == "raw":
            print(f"   📂 raw/")
            total += _download_folder_recursive(
                client, item_id, project_dir / "raw", "raw"
            )
        elif not item.get("is_folder") and name == "PROJECT.md":
            local_path = project_dir / "PROJECT.md"
            print(f"   ⬇  PROJECT.md...")
            if client.download_file(item_id, local_path):
                total += 1

    print(f"✓ Pulled {total} file(s) to {project_dir}/")
    return True


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    if len(sys.argv) < 3 or sys.argv[1] != "pull":
        print("Usage: python3 tools/sync_project.py pull <project-name>")
        print()
        print("Downloads raw/ source files from Google Drive into projects/<name>/raw/.")
        print("Wiki data (projects/<name>/wiki/) is managed by git — not touched here.")
        sys.exit(1)

    project_name = sys.argv[2]
    success = pull_project(project_name)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
