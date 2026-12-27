# Sources and FTS5 Search Guide

SAGE grounds every agent recommendation in your ingested source documents and tracks provenance down to individual text chunks.

## Ingestion Pipeline

```mermaid
flowchart LR
    IN["Manual Text / MOM JSON / MOM MD / MD / PDF / DOCX"]
    HASH["SHA-256 Deduplication (per project)"]
    DISK["FileStore (Persistent Disk)"]
    CHUNK["Parser & Bounded Chunker"]
    FTS["SQLite source_chunks + FTS5"]

    IN --> HASH
    HASH --> DISK
    HASH --> CHUNK
    CHUNK --> FTS
```

## Supported Source Types

| Source Type | Extension / Input | Extracted Provenance |
|---|---|---|
| `manual` | Text form on **Sources** page | `section: manual_input` |
| `mom_json` | `.json` export from MOM | `entry_index`, `speaker`, `timestamp` |
| `mom_markdown` | `.md` transcript export from MOM | `heading`, `line_start`, `line_end` |
| `markdown` | `.md` / `.markdown` | `heading`, `line_start`, `line_end` |
| `pdf` | `.pdf` | `page` number |
| `docx` | `.docx` | `section`, `paragraph_index`, `table_index` |

## Deduplication & Deletion

- Uploading or entering identical content twice in the same project is rejected (`409 Conflict`) via the per-project SHA-256 `content_hash` constraint.
- Deleting a source removes its database record, cascades to `source_chunks` (automatically updating the external-content FTS5 index), and deletes the raw file from `FileStore`.

## Searching & Inspecting Chunks

- The **Evidence & Sources** view prioritizes **Search Evidence (FTS5)** and your **Project Sources** table.
- Click **Add Problem Description** or **Upload Document / MOM** in the header to open a contextual slide-over drawer without leaving your search results.
- Results are strictly scoped to the selected project and ranked with BM25.
- Click **Chunks** on any source row to inspect its extracted segments, location metadata, and token estimates in a slide-over drawer.
