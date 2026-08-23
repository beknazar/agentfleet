# Mission-lens summaries + fleet search

## Problem
1. The per-machine summary line describes the latest artifact or side quest, not
   the session's mission. The operator reads "pushed REPORT.html" when the
   session is a fundraising analysis. (Operator feedback, 2026-08-23.)
2. There is no way to FIND the machine working on X. The operator scans 15 rows
   by eye. Sessions and external tools (agents querying the dashboard) have no
   search either.

## Solution
A. Summarizer (agent/af-status.py) emits a business-lens summary + a keyword
   index per machine.
B. Dashboard server (dashboard/server.mjs) exposes a fast in-memory search API.
C. Dashboard UI (dashboard/index.html) gets a command-palette search. (NOT in
   Codex scope - the orchestrator handles C separately. Do not edit index.html.)

## Requirements - af-status.py (Codex scope)
- Rewrite INSTRUCTION so the model returns:
  {"summary": "...", "needs": "...", "lane": "...", "keywords": ["...", ...]}
- summary format: "<mission + latest move> (<artifact>)" - max 12 words.
  MISSION RULE (verbatim into the prompt): name the session MISSION - the
  deal, customer, launch, investor, or system the whole session exists to
  advance - then the latest concrete action on it. An artifact filename is
  never the subject; it belongs in parens at most. A side quest never
  displaces the mission. If the mission is a portfolio (a contract slate, a
  launch calendar), name the portfolio, then the current item.
- lane: exactly one of deal|fundraise|gtm|infra|legal|hiring|ops|research|"" -
  the model picks; empty when unsure. Generic vocabulary only (public repo).
- keywords: 5-15 lowercase search terms covering ALL the ways the operator
  might look for this machine: company/person names, deal names, artifact
  filenames, feature/system names, tools, the lane word. Single words or
  short bigrams. The model generates them from the digest.
- Keep every existing safety property: deterministic state, fallback summary
  when no/broken model (fallback: lane="", keywords derived cheaply from the
  title+task words, dedup, max 15), clamp_summary stays; add clamp_lane
  (whitelist) and clamp_keywords (lowercase, ascii-fold, <=15 items, each
  <=32 chars, dedup).
- Emit lane + keywords in the cached status.json payload. Cache-compat: old
  cache entries without the fields must not crash; absent -> ""/[].
- The digest builder already emphasizes the latest exchange; ADD mission
  context: include up to 8 of the session's earlier HUMAN turns (first 120
  chars each) in the background strip so the model can infer the mission,
  clearly labeled background. Do not raise MAX_DIGEST above 4500.
- Update the module docstring example.

## Requirements - server.mjs (Codex scope)
- New GET /api/search?q=<query> endpoint on the existing HTTP server:
  - Case-insensitive, ASCII-folded substring + word-prefix match over, per
    machine: host name + numeric aliases (sp-w2 also matches "sp2", "w2",
    "2"), lane, summary, needs, keywords[], task, lastInstruction, state.
  - Score: exact keyword hit > host/alias hit > lane hit > summary/needs
    substring > task/lastInstruction substring. Multi-term queries AND.
  - Returns JSON {q, results: [{host, score, lane, summary, needs, state,
    matched: [field names]}]}, sorted by score desc, in <5ms from the
    existing in-memory snapshot (no disk, no fetch on the request path).
  - Also include machines with zero score ONLY when q is empty (returns all).
- Reuse the exact snapshot/cache structures server.mjs already maintains; do
  not add a second poller. CORS: same-origin default is fine; add
  "Access-Control-Allow-Origin: *" on this endpoint only (read-only data,
  the operator's agents call it from other hosts).
- Keep server.mjs dependency-free (no npm installs).

## Files to modify (Codex)
- agent/af-status.py
- dashboard/server.mjs
- README.md - one short section: the search endpoint and the new fields.

## Out of scope for Codex
- dashboard/index.html (UI overhaul happens in a parallel workstream).
- Any deployment. Do not run installers, do not touch ~/.local/bin.
- Do not commit. The orchestrator commits.

## Testing (Codex)
- af-status.py has no test suite: add agent/test_af_status_units.py with pure
  unit tests for clamp_lane, clamp_keywords, parse of a model reply with the
  new fields, fallback keyword derivation, and cache-compat (old cache entry
  without lane/keywords). Runnable via python3 -m pytest OR plain
  python3 agent/test_af_status_units.py (no pytest dependency - use assert +
  main). Must pass.
- server.mjs: add dashboard/test_search.mjs that stubs the snapshot with 3
  fake machines and asserts alias matching (sp2 -> sp-w2), keyword scoring
  order, AND semantics, empty-q returns all, and folded-case matching. Plain
  node, no framework. Must pass via: node dashboard/test_search.mjs.
- Style: match the existing files' comment discipline (comments explain WHY,
  reference incidents/decisions, never narrate the next line).

## Success criteria
- python3 agent/test_af_status_units.py exits 0.
- node dashboard/test_search.mjs exits 0.
- node --check dashboard/server.mjs passes; python3 -m py_compile
  agent/af-status.py passes.
- No change to any deterministic-state behavior in af-status.py.
