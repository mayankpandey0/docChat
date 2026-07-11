# Brain Sync Rule

## On Every File Creation or Modification

The Brain OS orchestrator (`C:/ObsidianBrain/orchestrator.py`) handles
all node creation automatically. You do NOT need to create nodes manually.

## What Gets Stored in Each Node

Full source code of the file — not a summary, not a description.
Node = file. Code in node = code in file. Always in sync.

## Your Job

1. On session start → read `C:/ObsidianBrain/docChat/index.md`
2. Navigate via Task Router in index.md
3. Read the node → work from node's code
4. After editing → node auto-updates (watcher handles it)

## Never Do

- Read raw source files if Brain node exists for it
- Manually create or update Brain notes
- Ingest or summarize files
- Scan entire codebase
