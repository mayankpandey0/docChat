# 🧠 BRAIN OS — Complete One-Time Setup

### Antigravity + Obsidian + C:/ObsidianBrain

> \*\*AGENT INSTRUCTIONS — READ FIRST\*\*
> This is a one-time setup file. Execute every step in order.
> Do not skip steps. Do not ask for confirmation unless explicitly told.
> After completion, this system runs automatically forever.

\---

## SYSTEM ARCHITECTURE

```
C:/ObsidianBrain/                    ← Master Brain (External, permanent)
├── orchestrator.py                  ← Watches ALL Antigravity projects
├── brain\_search.py                  ← Token-efficient code search
├── vault\_registry.json              ← Project → Vault map
│
├── docChat/                         ← Auto-created vault per project
│   ├── .obsidian/                   ← Obsidian config (auto)
│   ├── index.md                     ← Project router (agent reads this first)
│   ├── frontend/
│   │   └── Card.md                  ← Node = ACTUAL CODE of Card.jsx
│   └── backend/
│       └── auth.md                  ← Node = ACTUAL CODE of auth.js
│
└── projectB/                        ← Next project vault (auto)

\~/.gemini/GEMINI.md                  ← Global auto-load rule (every session)

<AnyProject>/
├── .agents/rules/brain-sync.md      ← Per-project sync rule
└── brain\_watcher.py                 ← Per-project file watcher
```

**How it works:**

1. `GEMINI.md` → Agent reads `C:/ObsidianBrain/<project>/index.md` on every restart
2. `index.md` → Routes agent to the correct node based on task
3. Each node → Contains ACTUAL FILE CODE (not description)
4. Agent reads only the node it needs → saves 90% tokens
5. `orchestrator.py` → New Antigravity project = new Obsidian vault auto-created
6. `brain\_search.py` → Agent searches nodes by keyword, never scans raw codebase

\---

## STEP 1 — Create C:/ObsidianBrain Directory

```bash
mkdir -p C:/ObsidianBrain
```

\---

## STEP 2 — Create Global Orchestrator

Create file: `C:/ObsidianBrain/orchestrator.py`

```python
"""
orchestrator.py — Brain OS Global Orchestrator
================================================
Watches your Antigravity workspace for new projects.
Each new project → new Obsidian vault auto-created in C:/ObsidianBrain/
Each new file in project → node with ACTUAL CODE saved in vault.

Usage:
    pip install watchdog
    python C:/ObsidianBrain/orchestrator.py

Run once. Runs forever in background.
"""

import os
import sys
import json
import time
import subprocess
from pathlib import Path
from datetime import datetime
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# ══════════════════════════════════════════════════════
#  CONFIG — Edit these two paths, nothing else needed
# ══════════════════════════════════════════════════════
ANTIGRAVITY\_WORKSPACE = Path("C:/Users/<YourName>/antigravity-workspace")
OBSIDIAN\_ROOT         = Path("C:/ObsidianBrain")
# ══════════════════════════════════════════════════════

IGNORE\_EXTENSIONS = {".pyc", ".log", ".lock", ".DS\_Store", ""}
IGNORE\_DIRS       = {"node\_modules", "\_\_pycache\_\_", ".git", ".obsidian",
                     ".agents", ".env", "dist", "build", ".next"}
REGISTRY\_FILE     = OBSIDIAN\_ROOT / "vault\_registry.json"
WATCH\_SUBDIRS     = \["frontend", "backend", "src", "lib", "components",
                     "api", "utils", "services", "pages", "hooks"]

active\_watchers = {}   # project\_name → Observer


# ── Helpers ────────────────────────────────────────────

def load\_registry() -> dict:
    if REGISTRY\_FILE.exists():
        return json.loads(REGISTRY\_FILE.read\_text(encoding="utf-8"))
    return {}


def save\_registry(registry: dict):
    OBSIDIAN\_ROOT.mkdir(parents=True, exist\_ok=True)
    REGISTRY\_FILE.write\_text(
        json.dumps(registry, indent=2), encoding="utf-8"
    )


def should\_ignore(file\_path: Path) -> bool:
    if file\_path.suffix in IGNORE\_EXTENSIONS:
        return True
    for part in file\_path.parts:
        if part in IGNORE\_DIRS:
            return True
    return False


def read\_code(file\_path: Path) -> str:
    try:
        return file\_path.read\_text(encoding="utf-8", errors="ignore")
    except Exception:
        return "# Could not read file content"


def ext\_to\_lang(suffix: str) -> str:
    mapping = {
        ".js": "javascript", ".jsx": "jsx", ".ts": "typescript",
        ".tsx": "tsx", ".py": "python", ".java": "java",
        ".css": "css", ".html": "html", ".json": "json",
        ".md": "markdown", ".sh": "bash", ".env": "bash",
        ".yaml": "yaml", ".yml": "yaml", ".go": "go",
        ".rs": "rust", ".cpp": "cpp", ".c": "c",
    }
    return mapping.get(suffix.lower(), "text")


# ── Node Creation (ACTUAL CODE stored) ─────────────────

def create\_or\_update\_node(file\_path: Path, project\_root: Path, vault\_path: Path):
    if should\_ignore(file\_path):
        return

    try:
        rel       = file\_path.relative\_to(project\_root)
        name      = file\_path.stem
        full\_name = file\_path.name
        folder    = str(rel.parent).replace("\\\\", "/")
        lang      = ext\_to\_lang(file\_path.suffix)
        code      = read\_code(file\_path)

        note\_path = vault\_path / rel.parent / f"{name}.md"
        note\_path.parent.mkdir(parents=True, exist\_ok=True)

        content = f"""# {full\_name}

\*\*Path:\*\* `{str(rel).replace(chr(92), "/")}`
\*\*Type:\*\* `{file\_path.suffix}`
\*\*Project:\*\* \[\[index]]
\*\*Updated:\*\* {datetime.now().strftime("%Y-%m-%d %H:%M")}

## Links
- \[\[{folder}]]
- \[\[index]]

## Code
```{lang}
{code}
```

"""
note\_path.write\_text(content, encoding="utf-8")
print(f"  \[Brain] ✅  {rel.name}  →  {project\_root.name}/{folder}/{name}.md")

&#x20;   except Exception as e:
        print(f"  \[Brain] ⚠️   {file\_path.name}: {e}")





# ── Index Builder ───────────────────────────────────────

def build\_project\_index(project\_root: Path, vault\_path: Path):
index\_path = vault\_path / "index.md"
tree = {}

&#x20;   for watch\_dir in WATCH\_SUBDIRS:
        base = project\_root / watch\_dir
        if not base.exists():
            continue
        tree\[watch\_dir] = \[]
        for f in sorted(base.rglob("\*")):
            if f.is\_file() and not should\_ignore(f):
                rel  = f.relative\_to(project\_root)
                tree\[watch\_dir].append((f.name, f.stem, str(rel).replace("\\\\", "/")))

    lines = \[
        f"# {project\_root.name} — Brain Index\\n\\n",
        "> \*\*Agent:\*\* Read this file first on every session.\\n",
        "> Navigate via Task Router. Never scan raw codebase.\\n",
        "> Each node below contains ACTUAL CODE of that file.\\n\\n",
        "---\\n\\n",
        "## 🗺️ Task Router\\n\\n",
        "| Task involves | Load this node |\\n",
        "|---------------|----------------|\\n",
    ]

    for folder in tree:
        lines.append(f"| {folder} | \[\[{folder}/index]] |\\n")

    lines += \["\\n---\\n\\n", "## 📁 All Nodes\\n\\n"]

    for folder, files in tree.items():
        if not files:
            continue
        lines.append(f"\\n### {folder}/\\n")
        for full\_name, stem, rel in files:
            lines.append(f"- \[\[{stem}]] — `{rel}`\\n")

    lines += \[
        "\\n---\\n\\n",
        "## ⚙️ Brain OS Meta\\n\\n",
        f"- Vault: `C:/ObsidianBrain/{project\_root.name}/`\\n",
        f"- Updated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\\n",
        "- Search: `python C:/ObsidianBrain/brain\_search.py <project> <keyword>`\\n",
        "- Each node = actual source code. Read node, not raw file.\\n",
    ]

    vault\_path.mkdir(parents=True, exist\_ok=True)
    index\_path.write\_text("".join(lines), encoding="utf-8")
    print(f"  \[Brain] 📄  {project\_root.name}/index.md rebuilt")





# ── Per-Project File Watcher ────────────────────────────

class ProjectFileHandler(FileSystemEventHandler):
def **init**(self, project\_root: Path, vault\_path: Path):
self.project\_root = project\_root
self.vault\_path   = vault\_path

&#x20;   def on\_created(self, event):
        if not event.is\_directory:
            p = Path(event.src\_path)
            create\_or\_update\_node(p, self.project\_root, self.vault\_path)
            build\_project\_index(self.project\_root, self.vault\_path)

    def on\_modified(self, event):
        if not event.is\_directory:
            p = Path(event.src\_path)
            # Only update if node already exists (avoid noise)
            rel       = p.relative\_to(self.project\_root) if self.project\_root in p.parents else None
            if rel:
                note = self.vault\_path / rel.parent / f"{p.stem}.md"
                if note.exists():
                    create\_or\_update\_node(p, self.project\_root, self.vault\_path)

    def on\_moved(self, event):
        if not event.is\_directory:
            create\_or\_update\_node(
                Path(event.dest\_path), self.project\_root, self.vault\_path
            )





def start\_project\_watcher(project\_root: Path) -> Observer:
vault\_path = OBSIDIAN\_ROOT / project\_root.name
vault\_path.mkdir(parents=True, exist\_ok=True)

&#x20;   # Initial full scan
    print(f"\\n  \[Brain] 🔄  Scanning {project\_root.name} ...")
    for watch\_dir in WATCH\_SUBDIRS:
        base = project\_root / watch\_dir
        if not base.exists():
            continue
        for f in base.rglob("\*"):
            if f.is\_file():
                create\_or\_update\_node(f, project\_root, vault\_path)

    build\_project\_index(project\_root, vault\_path)

    # Start observer
    observer = Observer()
    handler  = ProjectFileHandler(project\_root, vault\_path)
    observer.schedule(handler, str(project\_root), recursive=True)
    observer.start()
    print(f"  \[Brain] 👁️   Watching → {project\_root.name}/")
    return observer





# ── Workspace Watcher (New Projects) ───────────────────

class WorkspaceHandler(FileSystemEventHandler):
def on\_created(self, event):
if event.is\_directory:
project = Path(event.src\_path)
name    = project.name
if name.startswith(".") or name in IGNORE\_DIRS:
return
if name not in active\_watchers:
print(f"\\n  \[Brain] 🆕  New project detected: {name}")
registry = load\_registry()
registry\[name] = str(OBSIDIAN\_ROOT / name)
save\_registry(registry)
active\_watchers\[name] = start\_project\_watcher(project)
print(f"  \[Brain] 🏛️   Vault created: C:/ObsidianBrain/{name}/\\n")



# ── Main ────────────────────────────────────────────────

def main():
print("\\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
print("  🧠  Brain OS — Global Orchestrator")
print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\\n")

&#x20;   if not ANTIGRAVITY\_WORKSPACE.exists():
        print(f"  ❌  Workspace not found: {ANTIGRAVITY\_WORKSPACE}")
        print("  Edit ANTIGRAVITY\_WORKSPACE path at top of this file.\\n")
        sys.exit(1)

    OBSIDIAN\_ROOT.mkdir(parents=True, exist\_ok=True)
    registry = load\_registry()

    # Resume watchers for existing projects
    print("  \[Brain] 🔁  Resuming existing project watchers ...\\n")
    for project\_dir in ANTIGRAVITY\_WORKSPACE.iterdir():
        if project\_dir.is\_dir() and not project\_dir.name.startswith("."):
            name = project\_dir.name
            if name not in IGNORE\_DIRS:
                active\_watchers\[name] = start\_project\_watcher(project\_dir)
                registry\[name] = str(OBSIDIAN\_ROOT / name)

    save\_registry(registry)

    # Watch workspace for new projects
    workspace\_observer = Observer()
    workspace\_observer.schedule(
        WorkspaceHandler(), str(ANTIGRAVITY\_WORKSPACE), recursive=False
    )
    workspace\_observer.start()
    print(f"\\n  ✅  Orchestrator active")
    print(f"  📁  Watching workspace: {ANTIGRAVITY\_WORKSPACE}")
    print(f"  🏛️   Vaults location:    C:/ObsidianBrain/")
    print(f"  📊  Projects tracked:   {len(active\_watchers)}")
    print("\\n  Press Ctrl+C to stop.\\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\\n  \[Brain] 🛑  Shutting down ...\\n")
        for obs in active\_watchers.values():
            obs.stop()
        workspace\_observer.stop()
        for obs in active\_watchers.values():
            obs.join()
        workspace\_observer.join()
    print("  \[Brain] Stopped.\\n")





if **name** == "**main**":
main()

```

---

## STEP 3 — Create Brain Search Script

Create file: `C:/ObsidianBrain/brain\_search.py`

```python
"""
brain\_search.py — Token-Efficient Code Search
===============================================
Agent uses this to find relevant code nodes.
Never scan raw codebase. Always search here first.

Usage (agent calls this):
    python C:/ObsidianBrain/brain\_search.py <project> <keyword>

Example:
    python C:/ObsidianBrain/brain\_search.py docChat "login"
    python C:/ObsidianBrain/brain\_search.py docChat "useState"
    python C:/ObsidianBrain/brain\_search.py docChat "api/auth"
"""

import sys
import json
from pathlib import Path

OBSIDIAN\_ROOT = Path("C:/ObsidianBrain")


def search(project\_name: str, query: str, max\_results: int = 5):
    vault = OBSIDIAN\_ROOT / project\_name

    if not vault.exists():
        print(json.dumps({"error": f"Vault '{project\_name}' not found"}))
        return

    results = \[]
    query\_lower = query.lower()

    for md\_file in sorted(vault.rglob("\*.md")):
        if md\_file.name in ("index.md",):
            continue
        if ".obsidian" in md\_file.parts:
            continue

        content = md\_file.read\_text(encoding="utf-8", errors="ignore")

        if query\_lower in content.lower():
            # Extract code block
            code\_start = content.find("## Code")
            code\_preview = ""
            if code\_start != -1:
                code\_section = content\[code\_start:code\_start + 300]
                lines = code\_section.split("\\n")
                # Skip ``` fence lines, get actual code preview
                code\_lines = \[
                    l for l in lines\[2:10]
                    if not l.startswith("```")
                ]
                code\_preview = "\\n".join(code\_lines\[:6]).strip()

            # Extract path
            path\_line = next(
                (l for l in content.split("\\n") if l.startswith("\*\*Path:\*\*")), ""
            )
            file\_path = path\_line.replace("\*\*Path:\*\*", "").strip().strip("`")

            results.append({
                "node":         md\_file.stem,
                "node\_file":    str(md\_file.relative\_to(vault)),
                "source\_path":  file\_path,
                "code\_preview": code\_preview,
            })

        if len(results) >= max\_results:
            break

    if not results:
        print(json.dumps({
            "found": 0,
            "message": f"No nodes matched '{query}' in project '{project\_name}'",
            "tip": "Try broader keyword or check index.md for all nodes"
        }, indent=2))
        return

    output = {
        "found":   len(results),
        "query":   query,
        "project": project\_name,
        "results": results,
        "agent\_instruction": (
            "Read the full node file(s) listed in node\_file to get complete code. "
            "Do NOT read the raw source files directly."
        )
    }
    print(json.dumps(output, indent=2))


def list\_projects():
    projects = \[
        d.name for d in OBSIDIAN\_ROOT.iterdir()
        if d.is\_dir() and not d.name.startswith(".")
    ]
    print(json.dumps({"projects": projects}, indent=2))


if \_\_name\_\_ == "\_\_main\_\_":
    if len(sys.argv) == 1:
        list\_projects()
    elif len(sys.argv) == 2 and sys.argv\[1] == "--list":
        list\_projects()
    elif len(sys.argv) >= 3:
        project = sys.argv\[1]
        query   = " ".join(sys.argv\[2:])
        search(project, query)
    else:
        print("Usage: python brain\_search.py <project> <keyword>")
        print("       python brain\_search.py --list")
```

\---

## STEP 4 — Create Global Antigravity Rule (GEMINI.md)

This file loads automatically on EVERY session restart in Antigravity.
No manual command needed — ever.

Create file: `C:/Users/<YourName>/.gemini/GEMINI.md`

To find the correct path, run:

```bash
echo %USERPROFILE%\\.gemini
```

Then create the folder and file:

```bash
mkdir %USERPROFILE%\\.gemini
```

Write this content to `%USERPROFILE%\\.gemini\\GEMINI.md`:

```markdown
# Brain OS — Global Agent Rules

## On Every Session Start (Automatic)

1. Detect current project name from working directory
2. Read: `C:/ObsidianBrain/<project\_name>/index.md`
3. Do NOT read any raw code files yet
4. Use index.md Task Router to identify relevant nodes
5. Load ONLY the specific nodes needed for the current task

## How to Read Code (Token-Efficient Protocol)

NEVER do this:
- Read entire frontend/ or backend/ folder
- Scan multiple files to understand context
- Ask user to re-explain the codebase

ALWAYS do this:
- Step 1: Read `C:/ObsidianBrain/<project>/index.md`
- Step 2: Identify relevant node from Task Router table
- Step 3: Read that node — it contains ACTUAL FILE CODE
- Step 4: Work from the node's code

## How to Search (When Node is Unknown)

Run search script:
```

python C:/ObsidianBrain/brain\_search.py <project\_name> <keyword>

```

Read the returned node\_file path to get full code.

## Node Format

Each Brain node contains:
- File path and metadata
- ACTUAL SOURCE CODE of that file (not description)
- Links to related nodes

Read the node → you have the full code → start working.

## Rules

- Brain vaults location: `C:/ObsidianBrain/`
- Each project has its own vault: `C:/ObsidianBrain/<project\_name>/`
- Nodes update automatically — always fresh code
- Never create Brain notes manually — orchestrator handles it
- Never ingest files — watcher handles it
```

\---

## STEP 5 — Create Per-Project Sync Rule

For the CURRENT project (repeat for each new project):

Create file: `.agents/rules/brain-sync.md`

```markdown
# Brain Sync Rule

## On Every File Creation or Modification

The Brain OS orchestrator (`C:/ObsidianBrain/orchestrator.py`) handles
all node creation automatically. You do NOT need to create nodes manually.

## What Gets Stored in Each Node

Full source code of the file — not a summary, not a description.
Node = file. Code in node = code in file. Always in sync.

## Your Job

1. On session start → read `C:/ObsidianBrain/<this\_project>/index.md`
2. Navigate via Task Router in index.md
3. Read the node → work from node's code
4. After editing → node auto-updates (watcher handles it)

## Never Do

- Read raw source files if Brain node exists for it
- Manually create or update Brain notes
- Ingest or summarize files
- Scan entire codebase
```

\---

## STEP 6 — Install and Start Everything

### Install dependency:

```bash
pip install watchdog
```

### Edit orchestrator config:

Open `C:/ObsidianBrain/orchestrator.py` and set your actual workspace path:

```python
ANTIGRAVITY\_WORKSPACE = Path("C:/Users/<YourName>/antigravity-workspace")
```

Replace `<YourName>` with your Windows username.

### Start orchestrator (runs forever):

```bash
python C:/ObsidianBrain/orchestrator.py
```

\---

## STEP 7 — Connect Obsidian

1. Open Obsidian
2. Click **Open folder as vault**
3. Select any project vault: `C:/ObsidianBrain/docChat/`
4. To switch projects → `File → Open Another Vault → C:/ObsidianBrain/projectB/`

Each vault shows the full graph of that project's code.

\---

## STEP 8 — Verify Everything Works

Run this full verification:

```bash
# 1. Check Brain root exists
ls C:/ObsidianBrain/

# 2. Check scripts are there
ls C:/ObsidianBrain/orchestrator.py
ls C:/ObsidianBrain/brain\_search.py

# 3. Check global rule loaded
type %USERPROFILE%\\.gemini\\GEMINI.md

# 4. Test search script
python C:/ObsidianBrain/brain\_search.py --list

# 5. Test file watcher — create dummy file
echo "test" > frontend/test-verify.js
```

After step 5, within 3 seconds:

* `C:/ObsidianBrain/<project>/frontend/test-verify.md` should exist
* It should contain the actual code (`test`)

Clean up:

```bash
del frontend\\test-verify.js
```

\---

## STEP 9 — Report Back

When complete, reply with:

```
✅ Brain OS Setup Complete

Created:
- C:/ObsidianBrain/orchestrator.py
- C:/ObsidianBrain/brain\_search.py
- C:/ObsidianBrain/vault\_registry.json
- %USERPROFILE%/.gemini/GEMINI.md
- .agents/rules/brain-sync.md
- C:/ObsidianBrain/<project>/index.md

Orchestrator: RUNNING
Projects tracked: <N>
Vaults: C:/ObsidianBrain/
```

\---

## COMPLETE FLOW (After Setup)

```
Session restart
    ↓ (0 tokens — automatic)
Agent reads GEMINI.md rule
    ↓ (\~50 tokens)
Agent reads C:/ObsidianBrain/<project>/index.md
    ↓
User: "fix the login bug"
    ↓ (search if needed)
python brain\_search.py docChat "login"  →  returns node path
    ↓ (\~200 tokens — one node)
Agent reads C:/ObsidianBrain/docChat/backend/auth.md
    ↓
Node contains FULL auth.js source code
    ↓
Agent fixes bug using actual code from node
    ↓
File saved → watcher auto-updates node → Brain stays in sync

Total tokens: \~300  vs  3000+ (direct codebase scan)

```



ADDITIONAL SETUP 

def on\_deleted(self, event):

&#x20;   if not event.is\_directory:

&#x20;       p = Path(event.src\_path)

&#x20;       if should\_ignore(p):

&#x20;           return

&#x20;       try:

&#x20;           rel       = p.relative\_to(self.project\_root)

&#x20;           note\_path = self.vault\_path / rel.parent / f"{p.stem}.md"

&#x20;           if note\_path.exists():

&#x20;               note\_path.unlink()

&#x20;               print(f"  \[Brain] 🗑️   Deleted node → {p.stem}.md")

&#x20;               build\_project\_index(self.project\_root, self.vault\_path)

&#x20;       except Exception as e:

&#x20;           print(f"  \[Brain] ⚠️   Delete failed for {p.name}: {e}")



class ProjectFileHandler(FileSystemEventHandler):

&#x20;   def on\_created(self, event): ...

&#x20;   def on\_modified(self, event): ...

&#x20;   def on\_moved(self, event): ...

&#x20;   def on\_deleted(self, event): ...   ← here





class ProjectFileHandler(FileSystemEventHandler):

&#x20;   │

&#x20;   ├── def \_\_init\_\_(...)          ← line \~90

&#x20;   │

&#x20;   ├── def on\_created(...)        ← line \~95

&#x20;   │

&#x20;   ├── def on\_modified(...)       ← line \~105

&#x20;   │

&#x20;   ├── def on\_moved(...)          ← line \~115

&#x20;   │

&#x20;   └── def on\_deleted(...)        ←  ADD here   ✅

&#x20;                                     (after on\_moved )

│

│   ← class end

│

def start\_project\_watcher(...)     ← this function is after class





