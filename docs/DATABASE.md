# Persistence and retrieval

SQLite with foreign keys, FTS5 and schema migrations; no required embedding model. Use a dedicated DB worker or thread-local connections, WAL where supported, short transactions and busy timeout. Store cache blobs outside database by safe internal IDs; do not duplicate original user files.

## Proposed logical tables
| Entity | Key fields and purpose |
|---|---|
| targets | id, kind, canonical identity/path, display name, installed version, fingerprint, timestamps |
| observations | target id, type, structured data, source locator, observed at, fingerprint, expiry |
| sources | id, local/web kind, locator/URL, title, version, retrieved at, content hash, stale status |
| chunks | source id, text, offsets, extraction version, FTS indexed fields |
| facts | id, target id, statement, status, model/profile id, created/verified at, invalidation state |
| fact_evidence | fact id, source/chunk/observation id, relation |
| sessions/messages | target, role, content, created at, citations, model, retention flag |
| tutorials | title, steps, target/version, source links, user-confirmed outcome |
| folders/files | approved root, canonical path, size, mtime, type, hash, state |
| image_metadata | file id, dimensions, EXIF subset, perceptual hash, OCR, description, tags, analysis version/model |
| jobs | id, kind, scope, priority, progress, checkpoint, status, error, timestamps |
| profiles/preferences | non-secret settings, model path, projector choice, permissions, display preferences |

Use normalized relation tables where appropriate; final DDL belongs in migration files. Never persist ephemeral private-session content. FTS indexes for source chunks, facts, file text, OCR/descriptions and selected messages; maintain sync with source rows in transactions.

## Provenance and freshness
Separate directly observed facts, source-backed claims, user-confirmed outcomes, model inferences and unresolved/conflicting claims. Model output never becomes verified solely because it was saved. Preserve citations and source version/date. Invalidate dependent facts when app version, file identity/size/mtime/hash, parser/model version or web freshness changes. Keep historical records visibly stale where useful.

Retrieve scoped local facts first, rank FTS matches by relevance, target/version and freshness, deduplicate, cap chunks, then optionally add semantic retrieval. Context builder includes evidence IDs; UI resolves real references. No fabricated citations.

Index incrementally: lightweight metadata pass; hash when needed; OCR/vision only for selected deep jobs. Recheck changed files, mark missing files, do not silently remove history. Persist checkpoints and coverage. Hash collisions/perceptual similarity are not proof of identical content.

## Maintenance
User can inspect/edit/delete/reverify facts, prune cache, rebuild indexes, manage sessions, export selected knowledge and create versioned backups. Use SQLite backup API for consistent DB snapshots; include manifest, schema version and checksums of owned assets. Validate imports as untrusted, enforce safe paths, support preview and collision handling. Restore transactionally with pre-restore backup. Enforce quotas; evict reconstructible caches before durable knowledge. Test migration rollback and interrupted jobs.

## Implemented schema v1 (Phase 2)

The initial SQLite database contains sessions (ID, title, selected path list JSON, update timestamp) and messages (ID, session FK, role, content, creation time). Schema version is tracked via PRAGMA user_version; newer schemas are rejected without resetting. Foreign keys, cascade deletion, secure_delete, WAL and short busy timeout are enabled. The UI loads the latest 100 sessions and latest 100 questions per session, with bounded question size; additional history retrieval is a later phase. Private sessions are in-memory only. No assistant answers are generated or saved yet. Later migrations must add evidence, FTS, indexes and backup-before-upgrade without losing these records. Deletion is logical, not a guarantee of forensic erasure.
