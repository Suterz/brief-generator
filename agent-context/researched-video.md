# Researched video

## 2026-11-29 — Initial staging design

- Each phase uses a versioned skill and records exact skill, input, schema, runtime and model hashes. JSON decisions, raw responses, source snapshots and revisions are separate. Borrowed immutable version/lineage ideas from the MLflow Prompt Registry and W3C PROV-O; no tracking service dependency.
- Tested techniques to qualify separately: gap-directed searches (Open Deep Research), original passage/scoped evidence (SIFT), first-use definitions (18F), and a fresh novice-reader critique (Carpentries and independently worded doc-coauthoring technique). The initial implementation is a baseline, not evidence that any addition transfers.
