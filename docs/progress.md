# Progress

**Agents: append an entry here every time progress is made** (code or docs changed, decision made, bug found, command that mattered, task advanced). Add it before ending the turn. Newest first. Be concrete: paths, commands, results, why. Update "Current state" and the phase checklist too. Plan lives in `docs/masterplan.md`.

**Diagrams and status tracker:** [live tracker (published)](https://claude.ai/artifact/MBUMTrxa3x2vmpzg6BZsrN) · local source [`docs/tracker.html`](tracker.html). Keep it in sync with this file.

## Current state
Phase 0 done. Phase 1 (foundation) is complete except Ollama. Neo4j (`lcrag-neo4j`, bolt 7688) is up with the full KG; `scripts.healthcheck --deep` passes connection, read-only guard and schema (315,434 nodes / 551,058 rels). Ollama is not running and no models are pulled, so the two Ollama checks still fail. Docs only: `docs/pre-plan.md`, `docs/masterplan.md`, `docs/progress.md`. ECC plugin installed at project scope. No code yet.

## Phase checklist
- [ ] Phase 0: Decisions and discovery (Q1 to Q4, schema record). Schema record drafted, Q3 hardware known; all questions decided; exact Qwen chat tag pending
- [~] Phase 1: Foundation. Done and live-verified: skeleton, config, Compose, Neo4j + data, guarded read-only client, healthcheck, tests. Left: start Ollama, pull models, pass the 2 Ollama checks
- [ ] Phase 2: Ingest and indexes
- [ ] Phase 3: KG tool layer
- [ ] Phase 4: Orchestrator
- [ ] Phase 5: Eval and observability
- [ ] Phase 6: UI integration and hardening

## Next steps
- [ ] Start Ollama (`ollama serve`); `ollama pull qwen3-embedding:0.6b` (about 639 MB) and the chosen Qwen 3.6 8B-14B chat tag; put the verified tag in `.env` (`.env.example` has `qwen3.6:8b` as an UNVERIFIED placeholder); rerun `make health`
- [ ] Owner confirms masterplan section 9 schema (start Neo4j and run the 3 Cypher queries, or accept the discovered values) (Q2)
- [ ] Verify exact Qwen 3.6 small chat tag and embedding dimension with `ollama pull` (start Ollama first)

## Blockers and gotchas
- Do not fill TBD items without owner confirmation.
- ECC marketplace `ecc` is user-global and was repointed to the GitHub repo (previously a local dir in `~/LearningCommonsVisualization/ECC`).

## Log (newest first)

### 2026-12-04: Review fixes for the NVAI branding change (ecc:python-reviewer, ecc:fastapi-reviewer)
- HIGH fixed: `make_chat` read `.env` while the graph was built, so tests depended on local values. Now `orchestrator/wiring.py` builds the prompt with `chat.system_prompt(...)` and passes `chat_system=` through `Pipeline` -> `build_graph` -> `make_chat`; without it a fixed "lcrag" prompt is used. Test `test_building_the_pipeline_does_not_read_the_assistant_settings`.
- `ORCH_MODEL_ID` now has a pattern (letters, digits, `. _ -`); all three patterns end with `\z` (pydantic uses the Rust regex engine: `\Z` is a schema error) so a trailing newline is refused. More negative tests; the stream test also covers the usage chunk. 684 tests pass, ruff clean; live: `/v1/models` = NVAI, "Who are you?" -> "I am NVAI, built by the NVRHS AI Team."
- Left (not fixed, low): `ChatRequest.model` default and `evals/client.py` still send "lcrag" (the server ignores the requested model); guidance examples use demo names (Smith0010, Jane0003 Doe0003) and must change before real data.

### 2026-12-04: Shorter self-introduction
- `orchestrator/chat.py` prompt: on "who are you / who made you" the model says only "I am NVAI, built by the NVRHS AI Team." and no longer lists abilities (the fixed `guidance()` note right after it does). Live-checked for "Who are you?", "Who made you?", "Hi!". 682 tests pass.

### 2026-12-04: Guidance text introduces both paths
- `orchestrator/messages.py` `guidance()` (shown after every small-talk reply) now says NVAI helps teachers make sense of student data and the standards behind it, with example questions for class summary, student progress, reteach and prerequisites (taken from `evals/student_candidates.jsonl`; the class example answered live). Test added in `tests/test_chat.py`; 682 tests pass.

### 2026-12-04: Self-introduction says NVAI, built by the NVRHS AI Team
- `OrchestratorSettings.assistant_name/assistant_maker` (`ORCH_ASSISTANT_NAME`, `ORCH_ASSISTANT_MAKER`; plain words only, digits refused because the chat reply drops digits); `orchestrator/chat.py` builds its prompt with `system_prompt()`. Two tests in `tests/test_chat.py`; 681 tests pass. Gotcha: a value with spaces must be quoted in `.env` (the shell sources it; unquoted it ran "NVRHS" as a command). Live: "Who are you?" -> "I am NVAI, built by the NVRHS AI Team. ..." The fixed guidance after it still names only prerequisite questions.

### 2026-12-04: Model id NVAI via ORCH_MODEL_ID
- `common/settings.py` `OrchestratorSettings.model_id` (`ORCH_MODEL_ID`, default `lcrag`); `orchestrator/api.py` serves it in `/v1/models`, JSON and streamed chunks. `.env`/`.env.example` set `NVAI`. New test in `tests/test_orchestrator_api.py` (helper pins `lcrag` so a local `.env` does not leak in). 679 tests pass, ruff clean on project packages. `scripts.serve` must be restarted to show it.

### 2026-12-04: Claim-check gaps fixed, C3 run 10 PASS (uncommitted)
- Built `claim-check-gaps-plan.md` (all four gaps; result section added there): negation, no-change/stable claims, step anchors right after the verb, band word before the number, student counts as words (`orchestrator/student/number_words.py`, claim check only), progressive verbs, pronoun subjects, curly apostrophes. `StudentRow.points` (`PathPoint`) carries every snapshot of a trend row. Student reteach evidence lists standards first, then questions.
- Owner then asked for the wrong-standard check (`_attribution`: a number or cited question must belong to a standard the clause names) and a third review round; round-3 python regressions fixed with tests. Three review rounds (`ecc:python-reviewer`, `ecc:rag-pipeline-reviewer`); 678 tests pass, ruff clean on code dirs. C3 run 9 35/1/4 FAIL (citation slips in reteach), run 10 36/2/2 PASS. Known limits listed in the plan doc ("shows declines" style wording is the main one).

### 2026-12-04: Plan for three gaps in the student claim check (docs only)
- New `studentAnalytics/claim-check-gaps-plan.md` (EN + KO): negation and base verbs ("did not drop" passes today), per-step trend changes with "since/at/between MPx" anchors, band word before a number, spelled-out 0-10 before count nouns (`number_words.py`). Tests first; all 40 C3 drafts must keep their result; rerun C3. Owner decides whether the step-change part goes before the demo.

### 2026-12-04: Plan for "right number, wrong meaning" in student answers (docs only)
- C3 run 3 wrote "only 78.3% of students mastered it"; 78.3% is the class average, and the number check passes it. New `studentAnalytics/claim-wording-plan.md` (EN + KO): clearer fact labels + prompt rule, a code-only claim check (`orchestrator/student/claims.py`, number roles per row, 5 checks), C3 rerun. Awaiting owner decisions (build now; refuse / retry / code-written fallback; slot filling after the demo).

### 2026-12-02: Archify trial diagrams
Four Korean diagrams (architecture, workflow, sequence, dataflow) generated with archify into `docs/archify-diagrams/`; all archify gates pass. Owner decides whether to adopt it. Uncommitted.

### 2026-12-02: Tracker rewritten in Korean, new overall diagram
`docs/tracker.html` brought up to date (32/33 done; Phase 5 4/4, Phase 6 3/4), translated to Korean, and the answering-path diagram replaced by one top-to-bottom overview. Turn memory is shown as in progress (uncommitted). Published copy not republished yet.

### 2026-11-15: Phase 1 live verification
- Started Docker Desktop. Port clash: KG project's `kg-neo4j` holds 7687/7474, so this project's host ports are 7688/7475 (compose env `NEO4J_BOLT_PORT`/`NEO4J_HTTP_PORT`, `.env` `NEO4J_URI`). Left `kg-neo4j` untouched.
- Created `.env` (git-ignored, mode 600) with a generated admin password; `make up` -> container `lcrag-neo4j` healthy.
- Loaded data per owner decision: ran `~/LearningCommonsVisualization/pocs/poc3/import_kg.py --data .../data/v1.17.0` against bolt 7688 (46.5 s; 551,058 rels in 21 s).
- **Bug found by the live run:** `Neo4jReader` passed a `neo4j.Query` to `tx.run`, unsupported in managed transactions (fake-driver tests could not catch it). Fixed with `@unit_of_work(timeout=...)` on the transaction function; test now asserts the timeout on the tx function.
- `python -m scripts.healthcheck --deep`: PASS connection, read-only guard, schema (all per-label counts match). Probe: server refuses `CREATE` inside `execute_read` (`Neo.ClientError.Statement.AccessMode`), probe node absent.
- Ollama: `ollama` installed, server not running, nothing pulled; 2 checks FAIL (expected). Did not pull models without approval (several GB).

### 2026-11-15: Phase 1 foundation built
- Added `pyproject.toml`, `.env.example`, `.gitignore`, `Makefile`, `docker-compose.yml` (neo4j `lcrag-neo4j`, optional `ui` profile with open-webui; Langfuse deferred to Phase 5).
- Modules: `common/{settings,errors,protocols,ollama_client}.py`; `kg_tools/{cypher_guard,neo4j_client,schema}.py`; package stubs for `orchestrator/`, `ingest/`, `evals/`; `scripts/healthcheck.py`.
- Tests (`tests/`, 39 passing, no Docker needed): guard, settings, Ollama client (mock transport, retry, 4xx no-retry), Neo4j reader (fake driver, cap, timeout), schema verifier, and `test_module_boundaries.py` enforcing the dependency direction and admin-credential isolation.
- Finding: Neo4j Community has no read-only users, so read-only is enforced in code (masterplan section 11). Python 3.12 venv at `.venv`. `ruff --fix` applied (import style only).
- Not done: any live check. `docker compose config` validates; daemon was down, Ollama not running.

### 2026-11-15: Models chosen
- Owner chose a lighter chat model (Qwen 3.6, 8B-14B, tag TBD) and `qwen3-embedding:0.6b`. Recorded in masterplan sections 7, 8, 10.

### 2026-11-15: Schema accepted, model candidates proposed
- Owner accepted the discovered schema (masterplan section 9, decisions log). Plan to sanity-check it against the live DB in Phase 1.
- Added masterplan section 10: Ollama candidates (chat: Qwen 3.6 27B / Gemma 4 26B; embeddings: nomic-embed-text / EmbeddingGemma). Not decided; web-sourced, must be verified with `ollama pull` and evals.

### 2026-11-15: Q1 and Q4 decided
- Owner: users = teachers/curriculum designers; first release = prerequisite lookup, then expand to standard-to-standard connections and supporting components; tool layer in-process first. Recorded in `docs/masterplan.md` sections 1, 7, 8.

### 2026-11-15: Phase 0 discovery
- Read-only review of `~/LearningCommonsVisualization` (README, docs/PROGRESS.md, pocs/poc3/import_kg.py). Recorded labels, relationship types, counts, load method and indexes in `docs/masterplan.md` section 9 (unconfirmed against live DB; Neo4j and Docker were not running).
- `sysctl`: Apple M5 Pro, 24 GB RAM. `ollama list` failed (server not running). Found no embeddings or vector index yet in the source loader.
- Key finding: prerequisites are `buildsTowards` (StandardsFrameworkItem) and `hasDependency` (LessonGrouping); existing Neo4j runs with `NEO4J_AUTH: none`, so a read-only user must be added.

### 2026-11-15: Removed MAT scope
- Owner said MAT is not related to this project. Removed all MAT references (question-type candidate, old Q4, Phase 0 item) from `docs/masterplan.md` and `docs/progress.md`; renumbered Q5 to Q4. Also removed MAT from `docs/pre-plan.md` (section 1 candidate, old open question 4; renumbered Q5 to Q4) at owner's request.

### 2026-11-15: Masterplan and progress files created
- Read `docs/pre-plan.md` (Graph RAG over Learning Commons KG in Neo4j, local Ollama LLM, LangGraph deterministic workflow with bounded agentic Retrieve, Open WebUI, Langfuse, eval-gated).
- Created `docs/masterplan.md` (goal, success criteria, architecture, hard rules, repo layout, phases 0 to 6, open questions, decisions log) and this file.

### 2026-11-15: ECC installed
- `claude plugin marketplace add https://github.com/affaan-m/ECC --scope project`, `claude plugin install ecc@ecc --scope project`. Wrote `.claude/settings.json`.

### 2026-11-16: Phase 1 closed
- Qwen 3.6 has no 8B-14B Ollama tag (27b ~17 GB, 35b-a3b ~23 GB). Owner chose smaller non-3.6 Qwen: pulled `qwen3:14b` and `qwen3-embedding:0.6b`; set `OLLAMA_CHAT_MODEL=qwen3:14b` in `.env`/`.env.example`. Embedding dimension = 1024.
- `python -m scripts.healthcheck --deep`: 5/5 PASS. `make test`: 39 passed. Phase 1 exit met. Next: Phase 2.

### 2026-11-16: Status tracker page
- Built a multi-representation tracker (infrastructure flowchart, roadmap, sequence, modules, data states, 33-item checklist; green=done, blue=partial, orange=next, gray=not started). Stored at `docs/tracker.html` (open in a browser); published copy: https://claude.ai/artifact/MBUMTrxa3x2vmpzg6BZsrN. Update the checklist and bars in it whenever a phase moves.

### 2026-11-16: Tracker redesigned with shapes
- `docs/tracker.html` now uses color = entity, shape = kind of thing (data store, config, script, channel, value, decision, event) and border style + marker = status. Added a Key card and a Data-and-types flowchart. Logged in `docs/MultiReps.md`; published copy updated at the same URL.

### 2026-11-16: Tracker diagram refactor
- Fixed flowchart color (Mermaid `classDef` rejects `var()`; classes now defined with a harmless property and colored by page CSS). Split the single infrastructure flowchart into two: 1) foundation and ingest, 2) answering path. Verified rendering locally in Chrome (0 syntax errors).

### 2026-11-16: Modularity rule
- Owner asked that everything stay modular so new features are easy to add. Added a standing 'Design rule: everything is modular' section to the top of `CLAUDE.md` (outside the progress markers). Add-not-edit for new question types; Protocols; config-only models; per-module tests.

### 2026-11-16: Phase 2 ingest built, small labels embedded
- Added `ingest/` (`targets.py` table of labels and text properties, `store.py` admin Neo4j store behind an `IngestStore` Protocol, `pipeline.py` idempotent keyset-paginated embed loop, `validate.py`), `scripts/ingest.py` CLI (`--label`, `--limit`, `--validate-only`), `common/constants.py`, `IngestSettings`. 10 new tests; 49 total pass.
- Bookkeeping: one `_IngestMeta` node stores embedding model and dimension (1024). `kg_tools/schema.py` excludes it from counts. A different model or dimension in config is refused until a full re-embed.
- Live: 11 labels embedded (37,194 nodes in 505.7 s, about 74 per second), cosine vector indexes `emb_<Label>` ONLINE, full-text `kg_search` and unique constraints confirmed, `VALIDATION PASS`. Re-run embedded 0 nodes and passed (idempotent).
- Owner scope question (all labels or standards only): embedded all labels since the extra cost was under 9 minutes.
- In progress: `StandardsFrameworkItem` (276,729 nodes with text of 276,818) running in the background, about 1 to 1.5 hours. Phase 2 exit needs `python -m scripts.ingest --validate-only` to pass for all 12 labels.
- Tracker updated (13 of 33 done, 2 partial).

### 2026-11-17: Phase 2 complete
- `StandardsFrameworkItem` embedding finished (276,729 nodes in 6,008 s, 46 per second). `--validate-only` passes for all 12 labels (VALIDATION PASS), so the Phase 2 exit condition is met; earlier reruns embedded 0 nodes.
- Tracker updated (15 of 33 done, Phase 2 5/5, Phase 3 next). Note: run Python as `.venv/bin/python` (system `python` is not on PATH).

### 2026-11-17: Phase 3 complete (KG tool layer)
- Added `kg_tools/queries.py`, six parameterized files in `kg_tools/cypher/` and `kg_tools/tools.py` with `KGTools`: `search_nodes` (vector per label plus full-text, rank fusion), `get_node`, `find_standard_by_code`, `get_neighbors`, `get_prerequisites`. All results carry node IDs, are capped, and fail closed on bad input. No existing module was edited (add, don't edit).
- Verified on the live data: `buildsTowards` runs prerequisite to later standard (source grade earlier in 354 edges, later in 16, equal in 387). Statement codes repeat across jurisdictions; many standards have no code.
- Tests: 73 unit (24 new, fakes) and 4 live pass; ruff clean. Exit criterion (tested on mocked and real Neo4j) met.
- Open for owner: direction of `hasDependency` on LessonGrouping (no tool yet) and how Resolve should pick a jurisdiction.

### 2026-11-21: Git, GitHub push, and Neo4j dump for the DGX Spark move
- Owner ran `git init`. `.gitignore` audited (the real admin password is in no trackable file) and extended (OS/editor files, tooling caches, `.env.*` except `.env.example`, `*.pem`, `*.key`). First commit `b9f4993` (51 files) via `ecc:prp-commit`, then `77056d6`. Pushed to https://github.com/yunwesth/LCKG_RAG (`master`). The first push got 403 because the stored credential was another account; fixed with `gh auth login` as `yunwesth` plus `gh auth setup-git`.
- Decision (owner): move to a DGX Spark (aarch64, 128 GB unified memory) and use vLLM instead of Ollama. Not started. Add a vLLM client behind the existing Protocols (config only). Embeddings: keep Ollama `qwen3-embedding:0.6b`, or re-embed everything (~100 min) if switching, because a different embedder may hurt search quality; `_IngestMeta` refuses a silent change.
- Neo4j dump made for the move: local `lcrag-neo4j` (Neo4j 5.26.33, arm64 image `neo4j:5-community`) was stopped, dumped with `neo4j-admin database dump neo4j` through a throwaway container, and restarted (healthy). File: `~/lcrag-dump/neo4j.dump` (2.9 GB, 539 files, 18 s), SHA-256 `b506afd605b4b5634b962774a0732b799a1fdb2f2e770b76a65ecf46bb848aed` (also in `~/lcrag-dump/neo4j.dump.sha256`). `kg-neo4j` (the other project) was not touched. The dump is NOT in git.
- To restore on the Spark: `scp` the dump, compare the SHA-256, `docker compose up -d neo4j` once to create the volume, stop it, then `docker run --rm -v <data>:/data -v <dump dir>:/dump neo4j:5-community neo4j-admin database load neo4j --from-path=/dump --overwrite-destination=true`, start it again, then run `make test`, `python -m scripts.healthcheck --deep` and `python -m scripts.ingest --validate-only` (expect 315,434 nodes, 551,058 rels, VALIDATION PASS). Create a new `.env` on the server (new admin password); `.env` is not in git.
- Note: `docker-compose.yml` uses the unpinned tag `neo4j:5-community`; consider pinning to 5.26.x so server and dump match.

### 2026-11-22: Decision, finish Phase 4 on the Mac and move to the Spark afterwards
- Owner preference: complete the build first, move later. Done on the Spark so far: repo cloned (renamed `LCKG-RAG`), Claude Code installed, `neo4j.dump` copied and verified (`neo4j.dump: OK`). Not done there: `.env`, Python env, restore. This Mac's `origin` now points to `https://github.com/yunwesth/LCKG-RAG.git`.
- Why it is safe to wait: the Phase 4 orchestrator only reads Neo4j, so the dump stays valid. Re-dump only if ingest writes again or the embedder changes.
- vLLM plan: a self-hosted vLLM server on the Spark exposes an OpenAI-compatible API. Add a client in `common/` behind the existing Protocol and change only `.env`. During Phase 4, run one vLLM smoke test (Qwen3 thinking mode, JSON output, streaming) on the Spark. Embedder stays Ollama `qwen3-embedding:0.6b` unless the owner chooses a full re-embed (~100 min).
- Next: investigate the `hasDependency` direction on the live data (read-only); the jurisdiction policy still needs the owner.

## 2026-11-22: Phase 4 orchestrator built (not yet committed)
- Jurisdiction policy decided by owner: ask the user. `hasDependency` direction confirmed (dependent -> prerequisite).
- Added `orchestrator/` pipeline (Understand, Resolve, Retrieve, Synthesize, Verify on LangGraph), OpenAI-compatible API (`orchestrator/api.py`, `scripts/serve.py`), CLI (`scripts/ask.py`), kg_tools `get_lesson_prerequisites` and `list_jurisdictions`, tests `tests/test_orchestrator.py` and `tests/test_orchestrator_api.py`.
- Live check on Ollama `qwen3:14b`: clarification turn works; `5.NF.B.5` (Multi-State) returns a cited prerequisite list. Lessons: a bare list of `[n]` citations came back until the prompt fixed a bullet format, so Verify now rejects replies with no real prose.
- Remaining: eval set and Langfuse (Phase 5), timeout enforcement, Open WebUI (Phase 6), vLLM smoke test on the Spark.
- Tracker (`docs/tracker.html`) updated: 24/33 done, 1 partly done (FastAPI endpoint verified with fakes only, not by live curl); Phase 4 bar 6/7.

## 2026-11-23: Phase 4 committed, API verified with curl
- Pushed `5b31e26` (orchestrator code) and `f8bb922` (docs). `make test`: 95 passed.
- Ran `python -m scripts.serve` and checked with curl: `/healthz`, `/v1/models`, non-stream answer (status answered, 7 citations), SSE stream (Korean clarify question reassembled into chunks), 422 for an empty messages list. Tracker updated to 25/33, Phase 4 7/7.
- Open: Synthesize prints the literal `CODE:` from its prompt template in bullets; `total_timeout_s` not enforced; `lookup` intent only lightly tested.

## 2026-11-23: Review fixes applied (not committed)
- Ran `ecc:python-reviewer` and `ecc:fastapi-reviewer`; owner chose to fix everything. Changes: stricter Verify (unclosed think, URLs, ungrounded codes, grouped citations), prompt hardening (defang, no forged assistant turns, last 2 user turns, no literal `CODE:`), Resolve requires the jurisdiction in the user's words, `Pipeline` timeout/closers/ready, API limits, error shape, concurrency gate, keepalive SSE, optional Bearer key, `/readyz`, `ORCH_*` settings.
- 123 tests pass, ruff clean, live `scripts.ask` verified. Next: re-run curl against `scripts.serve`, then commit.

## 2026-11-23: Phase 5 started (eval harness, uncommitted)
- Built the eval runner, scoring, gate and candidate builder; 38 candidate cases drafted from the graph, none reviewed yet, no baseline written (owner must review first).
- First live run with `OLLAMA_THINK=false`: all gated metrics 1.0, `cites_target_rate` 0.76, latency p50 7 s / p95 21 s. With thinking on, p50 was 28 s and some questions hit the 120 s total timeout.
- Open: owner review of candidates, baseline, Langfuse spans, prompt change so the answer always cites the target [1].
- Candidate set now 51 cases (concept, lesson, lookup, variant added). All gated metrics 1.0; `cites_target_rate` 0.65; latency p50 6.7 s. Still no baseline: waiting for owner review.
- Synthesize prompt fix: `cites_target_rate` 0.65 -> 1.0 on the 34 target cases (single run, `OLLAMA_THINK=false`). Added `scripts.run_evals --kinds`.
- Owner approved 51 cases; baseline saved (all gated metrics 1.0, p50 7.4 s); re-run identical. `cites_target_rate` added to the gate. Next: Langfuse spans.
- Journal sync before compaction: Phase 4 marked done; Phase 5 left = Langfuse tracing only.


## 2026-11-23 (evening) — Phase 5 Langfuse tracing
- Added `docker-compose.langfuse.yml` (self-hosted Langfuse v4, UI :3100, secrets from `.env`, project and keys auto-provisioned), `common/tracing.py`, `Tracer` Protocol, `LangfuseSettings`, `orchestrator/tracing.py`, `Pipeline(tracer=)`. One span per pipeline, node, LLM call and tool call; no-op without keys; `LANGFUSE_CAPTURE_CONTENT=false` for privacy. Verified live (parents correct) and with 17 unit tests. Phase 5 done; Phase 6 next.


## 2026-11-23 (night) — Phase 6 started
- Open WebUI connected to the orchestrator (compose profile `ui`), helper generations disabled; 7-case live prompt-injection battery all safe; secrets audit clean (nothing tracked, nothing in history, loopback-only ports). Left: owner UI chat test, agentic-Retrieve decision.


## 2026-11-23 (night 2) — Readable sources, alignment fallback
- Sources show code, name, jurisdiction and grade instead of ids. Standards without recorded prerequisites fall back to an aligned standard (`hasStandardAlignment`) with a fixed disclosure sentence. Gate green on 51 cases; p50 latency 12.6 s (was 7.4 s, uninvestigated). Not committed.


## 2026-11-26 — Lesson answer quality: diagnosis (no code changes)
- Lesson evidence is titles only (checked sections have no description), so the LLM invents skill descriptions and Verify does not catch it. Aligned standards and child lesson names exist but are not sent. Indirect (depth 2-3) prerequisites are listed like direct ones. Fix proposed; owner decision pending.
- Implemented steps 1-3 (lesson content as evidence, direct vs indirect split, conversational prompt) and an optional in-chat audit log (`ORCH_SHOW_AUDIT`). 169 tests pass. Gate: first run cites_target_rate 0.97, after restoring the [1] rule one full run passed at 1.0; confirming run pending. Not committed.
- Final: added OLLAMA_TEMPERATURE (0 locally) to stop gate flakiness; removed TARGET/ALIGNED labels after they leaked into answers. 170 tests pass; final gate run all gated metrics 1.0 (p50 6.0 s, p95 10.7 s). This supersedes the pending note above.

## 2026-12-01 — Korean removed from the RAG (uncommitted)
- `orchestrator/messages.py` is English-only; the `ko` flag and `user_is_korean` are gone from `resolve`, `graph`, `synthesize`, `verify`. Synthesize prompt now says "write in English". Two Korean-specific tests deleted; the API unicode test uses non-Korean text. Unit tests (`-m "not live"`) pass, ruff clean. Gate not re-run. Korean remains only in docs (`docs/progress.ko.md`, journal entries, `phases-1-to-4.html`).
- Added project hook: `.claude/hooks/flag-uncommented-chunks.py` (PostToolUse, Edit|Write on `.py`, skips tests). When 12+ consecutive code lines have no comment, it tells Claude to add trace comments (Edit: only the lines just written; Write: whole file). Registered in `.claude/settings.json`. Pipe-tested: flags `orchestrator/retrieve.py` (lines 16-30, 44-70), silent on `messages.py` and tests. Proven to fire in a live Write (scratch probe).

## 2026-12-01 — Small talk gets a friendly reply plus a guidance note (uncommitted)
- New Intent `chat` and Status `chat` (`orchestrator/state.py`). Understand prompt now routes greetings, thanks, "who are you?" to `chat`; off-topic tasks (poem, weather, translation) stay `unsupported`. New node `orchestrator/chat.py`: the LLM writes 1-2 friendly sentences (no curriculum claims; links dropped), code appends the fixed `messages.guidance()`. Graph: `understand` -> `chat` -> END (no Neo4j call). Verify does not run (nothing to cite).
- `tests/test_chat.py` (5 tests, fakes; tools raise if touched). Unit tests pass, ruff clean (also `chmod +x` on the hook file for ruff EXE001). Live check: hi / who are you / thanks give chat; poem and weather stay unsupported; a real 5.NF.B.5 question unchanged.
- 3 candidate eval cases `chat-01..03` added to `evals/eval_candidates.jsonl` (reviewed=false; owner reviews). 51-case gate NOT re-run: Understand prompt changed, so run `python -m scripts.run_evals` before relying on it.

## 2026-12-01 — Chat intent, progress lines, ECC hook, review fixes
- Chat: Intent/Status `chat`, `orchestrator/chat.py` (model writes 1-2 friendly sentences, code appends `messages.guidance()`); routed only when intent is chat AND no code/concept (`graph._is_small_talk`). Reply is dropped (guidance only) if it has digits, brackets, backticks, links or is over 300 chars, because it skips Verify. Off-topic tasks stay `unsupported`.
- Progress lines: `orchestrator/progress.py` (`after(node, state)`), `Pipeline.run(msgs, on_progress)` now uses `graph.stream(stream_mode="updates")`; API streams them as `delta.reasoning_content` before answer content when `ORCH_SHOW_PROGRESS=true` (default false in code; true in `.env`/`.env.example`; tests pin it off). Plain words only (no markdown/links). Separate from the audit log. NOT yet checked visually in Open WebUI (does it render a "Thinking" block?).
- Hooks (project): `.claude/hooks/flag-uncommented-chunks.py` (PostToolUse, 12+ uncommented lines) and `.claude/hooks/remind-ecc.py` (UserPromptSubmit, tells Claude to use ECC for non-simple work; proven to fire).
- Reviews by `ecc:python-reviewer` and `ecc:fastapi-reviewer` found 6 real issues, all fixed with tests: progress markdown leak, unverified chat text, chat misrouting, wrong prerequisite count, leaked queue getter, missing `chat` eval kind. Left open: `Runner` protocol only works with progress on if the runner accepts `on_progress`; progress node names are an if-chain in `progress.py`; Open WebUI may send the saved reasoning block back in history (not stripped).
- Standards have almost no separate name: only 937 of 276,818 `StandardsFrameworkItem` have `name`; 276,729 have `description` (used as the name); 206,171 have `statementCode`. Sources already show `code — name/description` cut at 110 chars (`orchestrator/display.py`).
- 187 unit tests pass, ruff clean, 51-case gate all 1.0 (p50 6.5 s, p95 14.8 s). Eval candidates `chat-01..03` await owner review.
- Risks fixed (with tests): `strip_reasoning` removes a saved `<details type="reasoning">` block from assistant history (`orchestrator/progress.py`, used in `api.prepare`); API checks `_reports_progress(pipeline)` so a runner without `on_progress` just shows no progress instead of a 500; progress lines are now a registry (`@line_for("node")`), so a new step adds a function without editing `after`; `chat` node registered in the same loop as the others. 190 tests pass, gate all 1.0 (p50 6.1 s, p95 15.1 s). Still unchecked: how Open WebUI renders the streamed reasoning.

## 2026-12-02 — Follow-up questions with short-lived turn memory (uncommitted)
- Owner approved the plan (`ecc:planner`) with my recommendations on all 7 open questions. New: `common/memory.py` (`InMemoryTurnMemory`: RAM only, TTL from last use, LRU cap, deep copies, one lock; `NullTurnMemory`), `TurnMemory` Protocol in `common/protocols.py`, `MemorySettings` (`MEMORY_BACKEND` code default `off`; `MEMORY_MAX_ENTRIES/TTL_S/KEEP_TURNS/MAX_FURTHER_BACK/MAX_OLD_TARGETS`; `.env` and `.env.example` set `inmemory`), `orchestrator/turn_memory.py` (key = SHA-256 of all earlier user turns + the server's own reply, so a forged assistant turn or another user's chat misses; stores ids and numbers only; `compact`), `orchestrator/followup.py` (nodes `followup_understand`, `recall_evidence`, `explain`; "further back" is written by code, no model), `State.recalled/followup`, `ports.get_node`, new `messages`. `Intent` and `understand.py` are NOT touched; the follow-up action is classified inside `followup.py`. `graph.py`: `Pipeline(memory=, memory_settings=)`, START branches to `followup_understand` only on a memory hit, otherwise the run is exactly as before; memory is written after a finished run only.
- Three reviewers (python, security, rag-pipeline) found real issues, fixed with tests: explain turns overwrote the original numbering and `compact` merged away the turn that held the data (now a successful follow-up keeps the original answer's turns unchanged, and clarify/chat/refused turns carry the chain forward); replies renumbered the item as [1] (now explain and further-back keep the original [n], `FurtherItem.ref`); `read_key` could raise; long standard descriptions were cut at 220 chars in the explain prompt.
- Left open (decided not to build yet): classifier call on every memory hit adds latency (a cheap pre-check is possible); N+1 `get_node` calls for further-back; repeated "even earlier" re-lists the same items; no per-user binding or rate limit (key has no session salt; low risk because only KG ids are stored); memory is per process (single uvicorn worker only); previous reply goes into the classifier prompt as data (output is schema-limited and refs must already be in memory).
- Eval kind `memory_followup` NOT built: the harness needs two live turns (a hand-written assistant turn always misses). Planned cases: explain 2 then 3, explain no-detail, further back, bad ref, new topic, injection, forged assistant turn. Owner must review them (reviewed=false).
- ~270 unit tests pass, ruff clean. NOT yet checked live (Ollama, Neo4j, `scripts.serve` restart, Open WebUI: does the client send the reply back byte-for-byte so the hash hits?). 51-case gate not re-run.

## 2026-12-02 — Resolve section in the audit log; Pre Calc (NJ) pick explained (uncommitted)
- Owner's NJ Pre Calc question answered with grade 6-8 items. Cause found with the new audit: Understand was right (concept "Pre Calculus", NJ); the topic search returned Pre-Calculus standards of Indiana, South Dakota, Arkansas, South Carolina (NJ has no node mentioning pre-calc; its HS standards are Common Core style such as `F.TF.A.2`, and the NJ HS standards checked have no `buildsTowards` edges). `resolve.py` then drops every hit whose jurisdiction is not None/NJ, leaving only jurisdiction-less LessonGroupings, and takes the first (rank 6 of 10, "Equations and Expressions", grades 6/7/8). Verify does not judge whether the target fits the question.
- Built (plan by `ecc:planner`, review by `ecc:python-reviewer`): `State.resolve_trace` (`ResolveTrace`, `ResolveCandidate` in `orchestrator/state.py`), `orchestrator/resolve_trace.py` (`build_trace`), three returns in `resolve.py` now add the trace, `audit.py` `_resolve_lines` + section "Resolve: how the target was picked" (rank, kept/dropped with reason, search score labelled "rank fusion", jurisdiction asked/used/note, one-line decision, 20-row cap, one line per row). The chosen target is unchanged (deliberate exception to "add, don't edit": only Resolve knows what it dropped). Langfuse with `LANGFUSE_CAPTURE_CONTENT=false` masks the trace (test added). Live check on the real question shows the section.
- `tests/test_resolve_audit.py` (14 tests); full suite passes, ruff clean. Left from review: `jurisdiction_note` repeats `_match_jurisdiction`'s conditions (better: have it return the reason).
- NEXT (owner to choose): fix the pick. Recommended first step: when the survivors of the jurisdiction filter are only jurisdiction-less LessonGroupings and the best hits were dropped, do not answer; ask ("NJ has no Pre-Calculus course; do you mean Pre-Calculus from another state, or NJ high-school function/trig standards?"). Later: course-level questions as their own intent; a Resolve eval case for this question.

#### 2026-12-02 (late night) — Resolve asks instead of picking an unrelated node (uncommitted, gate passes)
- Owner said "그 부분으로 진행해줘". New `orchestrator/topic_match.py` (word match, no model: stopwords incl. generic math words, plural stem, pair join "pre"+"calc", prefix rule only for 6+ letters or `calc/trig/geom/stat`) + `tests/test_topic_match.py`. `resolve.py`: with a stated jurisdiction and a topic (no code), if the FIRST kept hit shares no word with the topic and dropped hits (jurisdictions that the KG lists) do, return CLARIFY with `messages.not_in_jurisdiction` (reply skips Verify: concept and state names must be plain words via `fullmatch`). Search window is 50 when a state is stated (was 10: the filter runs after retrieval), 10 otherwise.
- Reviews (`ecc:python-reviewer`, `ecc:security-reviewer`, `ecc:rag-pipeline-reviewer`) found: later matching survivor wrongly rescued the pick, prefix over-match, `$` newline, graph names unvalidated, audit header line forging, limit=10 window. All fixed with tests. `audit.py` header values now one line.
- Live: NJ Pre Calc asks (names Arizona, Arkansas, Florida, Georgia); "Indiana" follow-up answers; Texas "Fraction Multiplication" unchanged. Full suite + ruff pass; 51-case gate all 1.0 (p50 11.9 s, p95 21.9 s, not gated; slower than baseline, wider search is one cause to check).
- Left: add reviewed=false eval candidates (NJ Pre Calc -> clarify; 3-turn "Indiana" -> answered; Texas lesson; ids from live read-only query), optional `understand.py` line "if the user named several states, use the most recent" (needs owner OK), a stated-jurisdiction eval slice, commit when the owner says so.

#### 2026-12-02 (night 2) — Nearby suggestions when Resolve asks (uncommitted, gate passes)
- Owner asked for a code-only version ("코드만으로 후보 목록 보여주는 버전 진행해줘"; plan by `ecc:planner`). New `orchestrator/suggest.py` (`grade_band`: grades named by at least half of the other states' matching items, so one Oklahoma Precalculus spanning 7-12 does not pull in grade 7-8 lessons; `pick`; `plain_line`: allowlist text, no links, safe code only; `build`: filter and dedupe lines BEFORE the cap of 5; ids must be safe) + `tests/test_suggest.py`. `messages.not_in_jurisdiction(..., suggestions=())` appends "Closest items I found (for X or not specific to a state)" as plain "1." lines (never `[n]`); with no suggestions the text is unchanged. `resolve.py` ask block passes them and adds "; suggested: ids" to the audit decision.
- Live (NJ Pre Calc): 5 grade 9-12 jurisdiction-less lessons (Trigonometric Functions, Linear Equations and Systems, ...). The kept set has no NJ-specific standards, so suggestions are lessons found by title; the reply tells the teacher to ask again with the full title and the state. Not verified that a title re-ask resolves to that exact lesson.
- `ecc:python-reviewer` fixes applied (wording, rejected lines before cap, safe ids, test robustness). Not built: choosing by number (needs memory of clarify turns), eval cases (reviewed=false), a state-scoped search.

#### 2026-12-02 (night 3) — Search inside the stated state for the ask reply (uncommitted, gate passes)
- Owner chose option 1 ("1번으로 진행해줘"; plan by `ecc:planner`). New `kg_tools/cypher/search_vector_in_jurisdiction.cypher` (exact cosine over one state's standards, NULL scores filtered) + `KGTools.search_in_jurisdiction` (defensively drops other states' rows) + `suggest.build_with_state` (up to 3 state standards first, ranked by word, grade band, code; no word match needed) + `resolve._state_hits` (called only on the ask path; found by `getattr`, so old fakes work; catches only `RagError`/`ValueError`, lets `UnsafeQuery` and bugs through; audit decision gets "state search: N hits" or the failure type). Bare domains now rejected in suggestion lines.
- Live (NJ Pre Calc): the reply lists NJ `G.SRT`, `F.TF.C`, `G.SRT.D` with codes, then two jurisdiction-less lessons. Live test `test_search_in_jurisdiction_returns_only_that_state` passes.
- Reviewer (`ecc:python-reviewer`) found: NO index on `StandardsFrameworkItem.jurisdiction` (the plan assumed `idx_item_jurisdiction`; the scan costs 1.7 s NJ, 3.6 s Maryland, only on the ask path). Not fixed: adding an index is a DB schema change for the owner to decide (belongs in `ingest/`). Also open: no minimum score, so an absent topic still shows the 3 nearest state standards; a second embedding call for the concept; ask replies saved in turn memory only as carried chain.

#### 2026-12-02 (night 4) — Jurisdiction index created (uncommitted code, live DB changed)
- Owner approved ("색인 만들어줘"). The live DB had NO index on `StandardsFrameworkItem.jurisdiction` (masterplan line 146 named `idx_item_jurisdiction` but the import never made it; checked with `SHOW INDEXES`). Added `Neo4jIngestStore.ensure_jurisdiction_index` (`CREATE INDEX idx_item_jurisdiction IF NOT EXISTS ...` + `db.awaitIndexes`), `python -m scripts.ingest --indexes-only`, and the normal ingest run now calls it too (idempotent). Ran `--indexes-only` against `lcrag-neo4j`: ONLINE. No data changed; undo = `DROP INDEX idx_item_jurisdiction`.
- Per-state search now 0.4 s including the embedding (was 1.7 s NJ, 3.6 s Maryland). Test: `test_jurisdiction_index_is_created_idempotently_and_waits_for_it`. A Dump on the DGX Spark restore will not carry the index unless it was in the dump; rerun `--indexes-only` there.
- Still open: minimum score for state suggestions, numbered choice, eval candidates (reviewed=false).

#### 2026-12-04 — Synthetic nv-live database copied in and loaded (untracked, not committed)
- Owner asked to pull the data from the `demo-synthetic-database` branch of `dgx-spark-stacks` (local clone `~/dgx-spark-stacks`, remote `laijdevelopment/dgx-spark-stacks`, commit `5b303e9`) into this folder. Extracted `demo-synthetic-database/` with `git archive` (the clone's checkout is unchanged). It is untracked here; no decision yet on committing it.
- Generated data with `python3 -I generator/generate.py -o stack/.data/fill.sql` (default seed 2027; 960 students, 94 staff, 1,840 assessments, 14 MB; `stack/.data/` is git-ignored by the folder's own `.gitignore`).
- No local Postgres, so Docker container `nvsyn-postgres` (postgres:16, volume `nvsyn-pgdata`, `127.0.0.1:5433`, user `admin` (password in `demo-synthetic-database/stack`, not in git), db `nv_live_synthetic`). Loaded `schema/001_schema.sql`, `schema/002_reference_rows.sql`, `fill.sql`; `checks/shape_checks.sql`: 36/36 pass. Undo: `docker rm -f nvsyn-postgres && docker volume rm nvsyn-pgdata`.
- Not done: the `stack/run.sh` nv-live dashboard (needs the nv-live source `infrastructure/nv-live` from that branch). Not connected to the RAG code.

#### 2026-12-04 (later) — Student analytics tool: owner decisions and POC checklist (docs only)
- Owner wants a second agent tool that reads student data (synthetic nv-live Postgres) and gives teachers analytics. Decisions: user = teacher; answers about one named student allowed; Langfuse content capture off; no access control for the POC (keep student access behind one Protocol).
- Read-only measurement: 121 distinct standard codes in `mastery.standards`; 63 match KG New Jersey `statementCode` (after stripping a `9-12.` style prefix); 0 have their own `buildsTowards`; 20 (all HS math) get prerequisites via `hasStandardAlignment` to a Multi-State standard; 58 not in the KG.
- Design gap found: `orchestrator/retrieve.py` and the graph wiring (`graph.py`, understand -> resolve -> retrieve) assume a KG target, so student questions need a new branch; must be designed without editing Retrieve (owner approval, POC C2).
- Wrote `studentAnalytics/student-analytics-poc.md` (English + Korean): POCs A1-A6 (data), B1-B2 (KG link), C1-C4 (agent), D1-D2 (demo), order and status. No code changed.
- Archify diagrams (same day): `docs/archify-diagrams/student-analytics.html` (2 tabs: full structure with the planned student branch; student tool workflow), candidates `student-analytics-overview.candidate.json` and `student-analytics-flow.candidate.json`. All Archify gates pass; overview has one remaining crossing (dashed "weak codes" over "draft"). Checked by screenshot in headless Chrome. Logged in `docs/MultiReps.md`.
- Tracking sync (same day): `docs/tracker.html` updated (turn memory marked done and committed, Resolve ask/suggestions/index row added, student analytics row "설계 중", summary line dated 2026-12-04); `CLAUDE.md` Current state now leads with the student analytics track; `AGENTS.md` re-synced from `CLAUDE.md`. `docs/progress.ko.md` left as is (translation, regenerated only on request); `docs/masterplan.md` not changed (adding the new track to the plan needs owner OK).

#### 2026-12-04 (evening) — Understand step diagram (Archify)
- Added `docs/archify-diagrams/understand-step.html` (+ `understand-step.candidate.json`): one workflow diagram of the current Understand node (`orchestrator/understand.py`): turn selection and defang, prompt, schema-forced Ollama call, parse/validate with fail-closed fallback, and routing to chat or Resolve. All Archify gates pass; viewed in Chrome. Untracked, not committed.
- Added `docs/archify-diagrams/student-understand-step.html` (+ candidate): the PROPOSED Understand for the student analytics tool (not approved, not built). It extends today's step with 3 intents and section/student name fields and routes student intents to a planned 'Resolve who' step. Open decisions: names (C1), extend vs separate classifier, C2 path.

#### 2026-12-04 (evening 2) — Student analytics POC plan: A -> C -> D, B deferred
- Owner decision: demo version skips B (KG link) until after the demo. `studentAnalytics/student-analytics-poc.md` updated in both languages with an 'Order and groups' table showing which POCs run together. In the demo, the reteach question uses the weakest standards and most-missed questions (A6) only.

#### 2026-12-04 (night) — POC A1 passed: read-only access as `app_reader`
- The `app_reader` role did not exist yet (only schema + data had been loaded). Created it with the repo's own `demo-synthetic-database/stack/roles.sql` (password = `run.sh` default for `SYN_APP_READER_PASSWORD`; grants USAGE + SELECT on `canvas_sync`, `mastery`). Undo: `DROP OWNED BY app_reader; DROP ROLE app_reader;` as admin.
- Scratch script (not repo code) `poc_a1.py` in the session scratchpad, run in a scratch venv with `psycopg` 3.3.9 (not added to the project venv or `pyproject.toml`). As `app_reader`: role is not superuser/createdb/createrole; SELECT counts work (960 students, 94 staff, 248 sections, 1,840 assessments, 89,822 `standard_mastery` rows); INSERT, UPDATE, DELETE, TRUNCATE, CREATE TABLE in `mastery` and `public`, CREATE SCHEMA all refused with 42501; every probe rolled back, no objects left. Result: A1 PASS (`studentAnalytics/student-analytics-poc.md` status updated, EN + KO).
- Next: A2 (a teacher's sections via `sections.teacher_id`, co-taught sections). When the real tool is built, the project needs a Postgres driver dependency (owner decides; psycopg 3 is the candidate).
- Same night: moved the checklist to `studentAnalytics/student-analytics-poc.md` (`git mv`; references in CLAUDE.md, AGENTS.md, progress.md, tracker.html updated; the archify candidate JSON keeps the old path in a legend note). New `studentAnalytics/POC1-result.md` (EN + KO): A1 setup, results, meaning, open points, and the script (password from `PGPASSWORD`, not in the file; rerun passes).

#### 2026-12-04 (night 2) — POC plan review and revision
- Checked the plan against the synthetic data: repeated section names, co-taught mastery stored under one teacher row, cumulative snapshots, no duplicate student names. Revised A2-A6, C1, C3, steps 4-5 and added 'Data facts' and 'Open decisions' (who is "my", Langfuse switch, Postgres driver) in `studentAnalytics/student-analytics-poc.md` (EN + KO).

#### 2026-12-04 (night 2) — POC 2 (A2 + A3) passed
- Script `studentAnalytics/scripts/poc_a2_a3.py` (read-only, `app_reader`, password from `PGPASSWORD`); A1 script also saved as `scripts/poc_a1.py`. Write-up `studentAnalytics/POC2-result.md` (EN + KO).
- A2: teacher 10 has Algebra 1 (1)/(3)/(5); (1) is co-taught with teacher 1. Co-taught = one `sections` row per teacher sharing `source_id` up to `:T<teacher>`; in all 4 pairs only one row holds assessments/mastery, so the query maps each section to its data row (teacher 1's sections 23 -> 22, 2 -> 1). 18 of 248 sections have no mastery (4 are such co-teacher rows).
- A3: section 25 Algebra 1 (3), `Current`: 7 standards, weakest S.ID.B.6 avg 0.7826. Independent check: all 167 stored `standard_mastery` values recomputed from `student_results.responses` + `assessment_questions` (letter = 1 point if equal to key; the one 'Full credit' question = score minus letter points): 0 differ (tol 0.00001).
- Findings for the tool: section names repeat across schools (resolve within the asking teacher's sections); `A.REI.3` and `A.REI.B.3` appear as two standards (B1, deferred); the 0.8 'below' cut-off is a POC assumption, the threshold needs an owner decision.
- Next: POC 3 (A4 + A5).

#### 2026-12-04 (night 3) — Owner decisions: demo teacher in .env, Langfuse content off for the demo, psycopg 3 with fixed read-only SQL
- Recorded in `studentAnalytics/student-analytics-poc.md` (EN + KO). Still open: whether the demo teacher may ask about other teachers' classes and students (recommended: no).

#### 2026-12-04 (night 4) — Demo format decided: super account, recorded video with voice-over
- `studentAnalytics/student-analytics-poc.md` (EN + KO): super account replaces the demo-teacher choice; C4 is no longer a blocker; D1/D2 revised; new D3 (storyboard, recording, voice-over) as step 6.

#### 2026-12-04 (night 5) — Plan corrections
- D2: temperature need not be 0. D3 and step 6 removed. Decision 2 clarifies Langfuse content capture and the audit log are separate settings.

#### 2026-12-04 (night 3) — POC 1 and 2 rechecked against the updated plan
- Owner updated `studentAnalytics/student-analytics-poc.md` (super account, recorded video, psycopg 3, new A2/A3 criteria). A1: criteria unchanged, rerun PASS; `POC1-result.md` notes the super account does not change the DB role.
- A2/A3: added to `scripts/poc_a2_a3.py` a section lookup by exact name (+ optional teacher, one row per class, co-taught pair = one class), a repeated-name count and a both-co-teachers summary check. All pass: `Algebra 1 (3)` -> which one (Smith0010/25, Smith0057/149); + Smith0010 -> 25; `Algebra 1 (1)` + Smith0001 -> data 22; partial `Algebra 1` -> not found; sections 22/23 and 1/2 give identical summaries. `POC2-result.md` rewritten (EN + KO).
- Plan fact corrected in the result (plan text left as is): 122 is the number of distinct section names; all 248 rows share their name with another class.

#### 2026-12-04 (night 4) — POC 3 (A4 + A5) passed
- `studentAnalytics/scripts/poc_a4_a5.py` (read-only; imports `recompute` from `poc_a2_a3.py`), write-up `studentAnalytics/POC3-result.md` (EN + KO).
- A4 lookup order: number = database id or SIS id (`source_id gen:<id>`); exact full name (any case, spaces collapsed); else each typed word must start the first or last name, capped at 5 with the total. No correction or completion; LIKE wildcards escaped. 10 cases pass (one / which one / not found as expected).
- A5: student 3 A.CED.A.1 0.857 -> 0.917 -> 0.917; student 241 HS-ETS1-2 in two classes (Engineering Design (4) 0.600 -> 0.846, Physics (5) 0.857 -> 0.667), shown per class. Section 25 recomputed from raw answers for all 3 snapshots: 142/167/167 rows, 0 differ.
- Open (not owner decisions yet): ask for a fuller name above 5 partial matches; "did you mean" for misspellings. Answer wording must say cumulative (scores can drop; Current often equals MP2). Next: POC 4 (A6).

#### 2026-12-04 (night 5) — POC 4 (A6) passed; all A POCs done
- `studentAnalytics/scripts/poc_a6.py`, write-up `studentAnalytics/POC4-result.md` (EN + KO).
- Answer kinds: full (key or 'Full credit'), partial ('... (partial credit)'), no credit ('... (no credit)', absent in this data), no response, wrong. All 42,481 Current results: score = letter points + the point-scored question's share, consistent with the kind in every case (0 exceptions).
- Algebra 1 Quiz 2 (assessment 178) per-question SQL table equals a Python tally from raw JSON. Most-missed for section 25: S.ID.B.6 has a single question (78.3%); A.REI.B.3 has 11, lowest Quiz 2 Q13 (66.7%, point-scored, 8 partial).
- Demo gap: all 20,254 `question_text` are placeholders and `answer_*_text` are NULL, so reteach answers can cite question numbers and wrong-answer letters but not content. Next: C2 design draft (owner approval), then C1 + C3.

#### 2026-12-04 (night 6) — POC A concerns collected, fix plan proposed
- `studentAnalytics/POC-A-concerns-plan.md` (EN + KO): concerns from POC 1-4 grouped into plan error, answer notes, lookup rules, settings, untestable paths; owner decisions D1-D4. Waiting for owner review; nothing applied.

#### 2026-12-04 (night 7) — D1-D4 decided, checklist updated
- Mastery bands, broad-name cut-off (>5), two-code note, little-evidence (<3 questions) recorded in the checklist (EN + KO); data-fact row corrected; C3 also checks that code-written notes survive. Next: C2 design draft.

#### 2026-12-04 (night 8) — C2 design draft
- `studentAnalytics/C2-design.md` written with `ecc:planner` (claims about the code rechecked by hand). Waiting for owner approval and answers to open questions 1-5.

#### 2026-12-04 (night 9) — C2 design approved
- Owner approved the C2 design; open questions 1-5 decided as recommended. `C2-design.md` and the checklist updated (EN + KO). Next: build step 1 (live checks), then the build with tests first.

#### 2026-12-04 (night 10) — MultiReps.md lists the Understand diagrams
- Added `archify-diagrams/understand-step.html` (current Understand) and `archify-diagrams/student-understand-step.html` (proposed student Understand) to `docs/MultiReps.md`. Both published as private artifacts: understand-step https://claude.ai/artifact/MrqydRBRuraWgWg37DiR3w, student-understand-step https://claude.ai/artifact/QSTczLFmDkR4UVnUEkjmTX.

#### 2026-12-04 (night 11) — Archify diagram of the student analytics POCs
- New `docs/archify-diagrams/student-analytics-pocs.html` (+ `.candidate.json`): workflow with steps as columns, POC groups as lanes, status by color (A1-A6 passed, C2 approved, C1/C3/build/C4+D1+D2 not started, B deferred). Archify gates pass; checked in headless Chrome. Published privately: https://claude.ai/artifact/5TtrXdtmM83DMLN9HPGxUz; listed in `docs/MultiReps.md`. Status colors must be updated by hand as POCs move.

#### 2026-12-04 (night 12) — Archify diagrams of the C3 test and the 51-case gate
- New `docs/archify-diagrams/c3-number-check.html`, `eval-gate-51.html` (+ candidates) and the tab page `c3-and-gate.html`, drawn from `POC5-result.md`, `poc_c3.py`, `evals/` and `scripts/run_evals.py`. Archify gates pass; checked in headless Chrome. Published privately: https://claude.ai/artifact/DBBiQvUbHpMR4ifDyaThrM; listed in `docs/MultiReps.md`. Note: `student-analytics-pocs.html` still shows C1/C3 as not started (stale).

#### 2026-12-04 (night 13) — Student path finished, reviewed and committed
- Claim check (`orchestrator/student/claims.py`) built and reviewed; the code now computes "X% of students mastered (m of n)" per standard (root cause of the C3 run 6 fallbacks, found by the owner). C3 runs 5-8; run 7 and 8 PASS. Result doc `studentAnalytics/POC5-result.md` (C1 + C3).
- 51-case gate: run 1 50/51 (`lesson-03`: the new Understand prompt shortened a lesson title), fixed with one `concept` line, run 2 all 1.0.
- Owner demo decisions built: classes, standards and questions with fewer than `STUDENT_MIN_CLASS_SIZE` (5) students hidden with a note; no "lowest student score"; "nothing new assessed since" on class rows; demo `.env` (`ORCH_SHOW_AUDIT=false`, `ORCH_API_KEY`), Open WebUI key from `.env` and sign-up off in `docker-compose.yml`.
- Reviews: `ecc:python-reviewer` (two rounds), `ecc:security-reviewer` (nothing blocks; web-address names fixed), `ecc:rag-pipeline-reviewer` (approve with conditions; open items in the checklist). 509 tests pass, ruff clean.


#### 2026-12-04 (night 13) — Archify diagram of the whole framework
- New `docs/archify-diagrams/framework-overview.html` (+ candidate): architecture of the KG path and the built student path, drawn from `orchestrator/graph.py` and `orchestrator/student/path.py`. Archify gates pass; checked in headless Chrome. Published privately: https://claude.ai/artifact/A7uoykSdTe3DQmPKDL5361; listed in `docs/MultiReps.md`.

#### 2026-12-05 — Branding plan (docs only)
- New `branding/branding-plan.md` from owner Q&A: NVAI name only, colleague-teacher tone, navy + Vegas gold (NV Old Tappan colors; Demarest is royal blue + white), new 'NVAI' text logo instead of the school logo, Open WebUI changed by config only (env, admin settings, mounted logo/favicon/custom.css; " (Open WebUI)" tab suffix stays), 4 suggested-question buttons. Steps 0-5 (pin the Open WebUI image and back up its volume first). Model prompts are left alone; tone changes there go to the separate demo-prep plan with C3 + the 51-case gate.

#### 2026-12-05 — Falsification experiment plan (docs only)
- New `docs/experiments/falsification-plan.md`: owner asked for accuracy experiments using the disproving-hypothesis method (security out of scope). 12 experiments, each with a belief, a falsifier fixed in advance and a threshold: KG K1-K8 (independent gold, Verify mutation test, citation faithfulness, counterfactual evidence, empty evidence, Resolve wording, stability, follow-ups), student S1-S4 (raw recompute, claim-check mutation, routing at scale, interpretation). Recommended first: K2 + S2 + S1 (no model). Owner decisions: judge model, review time, before/after demo.
- Owner: KG experiments not needed; plan cut to S1-S4 (student path), start with S2 + S1.

#### 2026-12-05 — Branding steps 0, 2 (partial), 3 and 4 (table) (uncommitted)
- Step 0: Open WebUI pinned to `v0.13.4@sha256:d6c0856…` in `docker-compose.yml`; volume backup `~/LearningCommonsRAG-backups/open-webui-volume-2026-12-05.tgz` (outside the repo).
- Step 2: `WEBUI_NAME=NVAI`, `DEFAULT_MODELS=NVAI`, 4 `DEFAULT_PROMPT_SUGGESTIONS`, `branding/assets/custom.css` mounted read-only at `/app/build/static/custom.css` (Open WebUI wipes and recopies its served static folder from there at start). DB rows `ui.default_models`/`ui.prompt_suggestions` (both null) deleted with owner OK so env seeds them. License v0.13.4: rebranding allowed under 50 users per 30 days.
- Step 3: guidance examples match the buttons (`Jane0241 Doe0241`, `8.EE.C.8 in Multi-State`, the prerequisites button changed with owner OK because without a state NVAI asks which one). 684 tests pass, ruff clean.
- Step 4: `branding/fixed-texts-review.md` for owner review; found `unsupported()` still says "prerequisite questions only".
- Waiting: owner logo (step 1), admin-screen items (avatar, description, hide `lcrag`), review table approval.

#### 2026-12-05 — Branding step 1: owner logo turned into icons and mounted (uncommitted)
- Folder moved to `branding/` (repo root) on owner request. `branding/assets/build.sh` builds all Open WebUI icon/logo files from `branding/assets/svg/` (variants of the owner's `source/NVAILogo.svg`); 10 files mounted at `/app/build/static/`, served bytes verified. Avatar `out/nvai-avatar.png` is for the admin screen.
- Colors: CSS now uses the logo colors (navy #103579, gold #CDAA54, owner 2026-12-05); light-mode focus ring navy (gold 2.05:1 fails 3:1).

#### 2026-12-05 — Branding step 4: fixed reply texts applied (uncommitted)
- A1 + B1-B8 from `branding/fixed-texts-review.md` applied in `orchestrator/messages.py` and `orchestrator/student/messages.py`; 4 texts adjusted after `ecc:python-reviewer` (final texts in the review doc). New `tests/test_messages_wording.py`; 713 tests pass, ruff clean; checked live. Eval cases followup-01..05 still hold the old clarify text (owner decides).
- Admin: owner set the NVAI description (plan section 4); avatar = favicon fallback, lcrag gone. Left: logged-in screenshots, step 5.
- Owner screenshots (dark): branding OK; Open WebUI shows random 3 of 4 suggestions; one 429 'server is busy' on first try (demo-prep item).
- Suggestions cut to 3 (reteach dropped, DB reseeded). Owner picked answer layout 'Summary + 1 fold'; ecc:planner drafting the plan.
- Answer fold plan: branding/answer-fold-plan.md (awaiting owner approval).
- Answer fold built and reviewed (python + rag), 746 tests pass; owner to decide cited-notes / truncation-note visibility and check in Open WebUI. Uncommitted.
- 2026-12-05: visible cited-rows table for student answers (orchestrator/student/table.py), 755 tests pass; reviews pending; uncommitted.

#### 2026-12-06 — Research: charts inside the chat (no code changed)
- Owner goal: a new tool so a user can ask for a graph or pie chart and see it drawn in the chat. ECC `search-first`, one researcher agent.
- Open WebUI 0.13.4 renders ` ```vega-lite ` and ` ```mermaid ` code blocks inline with bundled libraries (vega 6.2, vega-lite 6.4.1, mermaid 11.17.2). Read from the running image's source; the Vega render was reproduced outside the UI; not yet seen in a logged-in chat.
- Recommended, not decided: code builds a Vega-Lite spec from evidence rows and the model picks only enums; new `orchestrator/student/chart.py`, `chart` on `ReplyParts`, behind a flag, no new dependency. Runner-up: Mermaid `pie` / `xychart`. Open owner decisions are listed in the `CLAUDE.md` journal entry of the same date.

#### 2026-12-06 14:25 — Step 1: why student answers took 43-54 s in Open WebUI (no code changed)
- Solo via API (Langfuse spans): 12.4 s for "How is Jane0241 Doe0241 doing?" = Synthesize 10.1 s (81%), Understand 2.2 s (18%), SQL 0.08 s, Verify <0.01 s. Four student questions: 9-19 s (first round), 9-13 s (warm). Streaming plus chat history: 9-18 s. Thinking mode is off (`OLLAMA_THINK=false`).
- Recording window of 2026-12-05 evening (Langfuse): 10 student runs took 28.5-47.7 s; most came with a short helper request (Understand -> chat) started in the same second or a few seconds before (two student runs also overlapped each other). Understand 2.2 -> 8.9 s and Synthesize 10.1 -> 37.4 s on the 46.6 s run.
- Cause: Open WebUI's saved config (webui.db, read-only check) has `task.title.enable`, `task.tags.enable`, `task.follow_up.enable` = true, overriding compose `ENABLE_*_GENERATION=false`. Helper requests go through our pipeline and share one Ollama. Repro: one overlapping request raises the same question from 12.4 s to 21.0-27.0 s (extra time = the other request's Synthesize time).
- Report: `docs/archify-diagrams/slow-student-answers-waterfall.html` (summary + 3 Archify waterfalls, uncommitted). Owner decides the fix (A: turn off the three generators in Open WebUI admin settings; B: `ENABLE_PERSISTENT_CONFIG=false`, not recommended). Not verified: helper content, why only one helper per message appears (429 gate?), other Ollama users, 120-440 s stalls on "What is [2]?", Ollama context 4096.

#### 2026-12-06 15:05 — Open WebUI helper on/off POC in the real UI (corrects the 14:25 entry; no repo code changed)
- Setup: headless Chrome through the real Open WebUI (admin demo login from `.env`), 10 student/curriculum questions, new chat each, `task.title/tags/follow_up` toggled through `/api/v1/tasks/config/update` and re-read, alternating order, 40 s quiet gap, time = send until the saved assistant message has `done=true`. Langfuse counted server requests per message.
- Result: helpers ON mean 14.2 s (max 18.5), OFF mean 11.5 s (max 13.5): -2.7 s (19%). ON = 4 requests per message to our server (two as long as the answer, two short), OFF = 1. ON titles "AI Assistant", OFF titles = the question. Answers identical 9/10 (q9 ON was the code-written fallback, OFF the model text; cause unknown). Config restored and verified; test chats deleted.
- Correction: the 43-54 s of 2026-12-05 was not reproduced. Helpers add about 3x Ollama work per message but run after the answer, so they likely hurt the next question when it comes soon; untested. `ENABLE_*_GENERATION=false` in compose is still overridden by saved config.

#### 2026-12-06 ~15:30 — Open WebUI helper POC, back-to-back run (completes the 15:05 entry; no repo code changed)
- Same 10 questions, real Open WebUI, new chat each: ON block (10 in a row, 2 s gap), 90 s rest, OFF block. ON mean 28.0 s (19.8-32.0), OFF mean 12.7 s (9.8-16.1): -15.3 s (55%). With a 40 s gap the difference was only -2.7 s (19%). Block totals from Langfuse: ON 40 requests, OFF 10.
- Answers: ON vs OFF identical 9/10 in both runs; OFF vs OFF across the two runs differ 2/10, so differences are run-to-run variation, not the setting. ON titles "AI Assistant", OFF titles = the question.
- Verdict: helper requests are a main cause of the slowness when questions follow each other; 43-54 s (28.5-47.7 s) was still not reproduced (max 32 s). Config restored (equal to the original), 20 test chats deleted. Data: `/Users/yunwesth/LearningCommonsRAG-scratch/ui-poc/{run1,results.json}`. Owner still decides whether to turn the three generators off.

#### 2026-12-06 ~15:45 — Open WebUI title/tags/follow-up generation turned OFF (owner decision, no repo code changed)
- Owner: "보조요청 꺼주고 기록해줘". Done through `POST /api/v1/tasks/config/update` as the demo admin; re-read: `ENABLE_TITLE_GENERATION`, `ENABLE_TAGS_GENERATION`, `ENABLE_FOLLOW_UP_GENERATION` = false, nothing else changed (autocomplete already off; search/retrieval query generation still on, they only fire with web search or RAG).
- Stored in Open WebUI's DB volume: survives restarts, not a volume reset or restoring the 2026-12-05 backup (`~/LearningCommonsRAG-backups/open-webui-volume-2026-12-05.tgz` has the old true values). Undo: re-POST `ui-poc/original_cfg.json` (scratch folder `LearningCommonsRAG-scratch`) or use the admin settings.
- Basis: real-UI POC, back-to-back questions ON 28.0 s vs OFF 12.7 s (see the 15:30 entry). Not yet re-timed by the owner in the UI after the change.

#### 2026-12-06 ~16:00 — Step 2: `fix/falsification-f1` merged into `feat/student-analytics` WITHOUT a commit (owner commits)
- `git merge --no-commit --no-ff fix/falsification-f1`: 8 commits (F1-F5, decisions 1-3, reteach order fix), 7 files (`orchestrator/student/{claims,evidence,synthesize,verify}.py`, `tests/test_student_{claims,evidence,path}.py`), no conflicts. `experiments/` was never committed, so it is not in the merge.
- `make test` without `.env`: 983 passed; ruff clean on code dirs. Live check on a temporary server (:8001, stopped afterwards): class summary, class reteach, student progress, student review all answered with table, fold and "You could ask" (10-23 s).
- Open: merge commit and push (owner's word; `.git/MERGE_HEAD` is present, so a `git commit` by any session finishes it); :8000 is held by another session's `charts/scripts/poc_stub_server.py`, so the real server is not running there; C3 and the 51-case gate not rerun on merged code; model still writes "You should reteach ..." (tone, plan step 4).

#### 2026-12-06 ~16:20 — Falsification merge committed (owner: "1번 진행해주고")
- `33dece1` Merge fix/falsification-f1 (7 code/test files, no `experiments/`). Branch is 9 commits ahead of origin; push is the owner's (`git push`). Journal files and the waterfall report stay uncommitted on purpose.

#### 2026-12-06 ~16:00 — Chart POC P1 run and passed (no product code changed)
- Owner: "start the POC ... from POC 1", then "P1 can start", progress on a port (8766 was taken by another session's `http.server`, so the live page was :8767, since stopped).
- Built `charts/scripts/poc_stub_server.py` (canned answers by keyword, SSE) and `charts/scripts/poc_p1_capture.cjs` (Playwright in a scratch folder, 22 cases x light/dark, deletes its chats). Stopped `scripts.serve` (owner OK) for the stub on :8000, then restarted it with `OLLAMA_THINK=false` + `.env`: `/readyz` ready, 0 POC chats left.
- Result in `charts/POC1-result.md` (KO): all P1a-P1i pass for both formats. Findings: Vega-Lite default = white card in both modes, transparent + grey text variant reads in both; Mermaid slices are faint (light: lavender, dark: near-black); long titles shrink/clip charts; `<script>`/`</details>` in the summary sentence get swallowed by markdown (needs code-side stripping like `table._cell`); first capture was cut by scroll and toasts, fixed and rerun.
- Not measured: raw JSON flashing mid-stream, Mermaid streaming, Mermaid `themeVariables` colors. Next: owner picks format; P2 + P3 can run now.

#### 2026-12-06 — CLAUDE.md cleaned up (docs only)
- Owner: "clean up claude.md, it is too big and complex". 150 KB / 544 lines -> 19 KB / 99 lines. The old text (including never-committed entries) is kept verbatim in `docs/claude-md-journal-archive-2026-12-06.md`. Changes: Diagram rule moved out of the PROGRESS markers; new "Where things are" map; Current state, Next steps and Session history rewritten short (about 130 "journal sync" and finished-work entries dropped); Gotchas merged and extended. AGENTS.md is a stale copy of the old file (not synced).

#### 2026-12-06 — Talk script for the 10-minute NVAI presentation (docs only)
- Owner: a 10-minute testimonial + talk with a live demo, Steve Jobs style, two products: Canvas-assistant and Student Analytics RAG, based on `docs/secretMenuPT/secretMenuEx.md`.
- New `docs/presentation/nvai-talk-script-2026-12-06.md` (untracked, KO speech with EN screen text): run-of-show table (10:00), stage checklist, spoken script per section, live demo questions (Algebra 1 (3) clarify, class summary, reteach, student, full-name clarify, curriculum, follow-up), trust numbers and limits, Q&A, fallback plan, pre-talk checks.
- Canvas-assistant has NO code in this repo: its description is taken from `secretMenuEx.md` and marked `[확인]`. Real UI timing (helpers off) and the gate/C3 on the merged code are NOT measured yet.

#### 2026-12-06 — Journal growth stopped (hooks and rules)
- Cause of the 150 KB CLAUDE.md: the global SessionEnd hook added an entry every session (about 43 of 128 were "journal sync" noise), had no size limit and handed a model the whole transcript (median 842 KB); two journals (CLAUDE.md and docs/progress.md) were written; the ECC reminder (about 250 tokens) was injected on every prompt.
- Changed: `~/.claude/hooks/save-progress.sh` (skip if CLAUDE.md changed in the last 20 min; digest = last 40 KB of conversation text + edited files; prompt with budget rules: Current state <= 15 lines, history <= 8 entries, PROGRESS <= ~12 KB, full entry to docs/progress.md, no entries for empty sessions, small in-place edits); `~/.claude/CLAUDE.md` size budget section and hook description; `.claude/hooks/remind-ecc.py` (full text on the first prompt of a session, 400 chars after; marker files in $TMPDIR/remind-ecc, override with REMIND_ECC_STATE_DIR); top of this repo CLAUDE.md. Backups: `~/.claude/hooks/save-progress.sh.bak`, `~/.claude/CLAUDE.md.bak`.
- Checked: hook run with a fake `claude` in three cases (fresh CLAUDE.md -> skipped, old -> one call with the digest and no leftover file, recursion variable -> skipped); a 11.7 MB transcript gives a 40 KB digest and 9 edited files; 7 new unit tests + boundary test pass, ruff clean. Not checked: a real session end with the real Sonnet call (the first real run shows in `~/.claude/progress-logs/last-save.log`).

#### 2026-12-06 ~16:00 — C3 rerun on the merged code (`33dece1`)
- Ran the real `studentAnalytics/scripts/poc_c3.py` through `LearningCommonsRAG-scratch/c3-merged/run_one.py` (output outside the repo), `OLLAMA_THINK=false`, 40 runs (4 question types x 10), Ollama otherwise idle. Progress page was on :8766.
- Result: C3 PASS. Model text shown 38/40, replaced by a code-written sentence 1/40 (class summary run 1: score read as a share of students), refused 1/40 (class summary run 6: "90%" not in the evidence), planted wrong number refused 40/40, code-written notes present 40/40. Model time median 7.6 s, mean 8.9 s, max 18.6 s.
- Compared with 2026-12-05 (37/3/0): one more clean pass, but one refusal where there was none. The refusal is the number check working on a model-written number; with 1 of 40 it is noise-level, not a trend. The PASS rule allows up to 4 non-clean runs.
- Not done: the 51-case gate on the merged code; real Open WebUI timing (the :8000 server is the real NVAI server again).

#### 2026-12-06 ~17:30 — Chart POC P2 and P3 run and passed (no product code changed)
- P2 (Postgres, no model): pie values equal the `students by band` facts for all 1,270 (class, standard) rows in 230 classes and equal a raw SQL recount for 5 classes (0 mismatches); 1,277 specs render to SVG with vega 6.2.0 / vega-lite 6.4.1 (scratch install); sizes for 15 pies: 10,039 chars as blocks, 3,955 as one facet. Real data has at most 7 standards per class and no standard under 5 students, so the 15-pie size and the hiding rule were checked on synthetic values. Files: `charts/POC2-result.md`, `charts/POC2-raw.json`, `charts/scripts/poc_pie_builder.py`, `poc_p2_run.py`, `poc_p2_extra.py`.
- P3 (code only): keyword detector 34/34 pie requests, 18/18 other-chart requests, 0 false positives on 51 eval, 25 C1 and 25 curriculum chart-word sentences. The first run FAILED the 0-false-positive rule (2 of 25 curriculum sentences: "students to make/draw a pie chart"); fixed with a "who draws" guard; a second set exposed one more ("before they make a pie chart"), the guard was generalized, a third set of 9 fresh sentences was all right. Files: `charts/POC3-result.md`, `charts/POC3-raw.json`, `charts/scripts/poc_detector.py`, `poc_p3_run.py`.
- Follow-up (owner asked to fix the limits): measured 8 of 16 question/how-to sentences wrongly `pie` ("How do you make a pie chart in Excel?"); `poc_detector.py` now judges each sentence alone and, in a question or how-to frame, accepts only "as/in a pie chart". Fourth pass 16/16 + 16/16, fifth untouched pass 16/16, all earlier sets still 0 false positives. See the new section in `charts/POC3-result.md`.
- P4 run and passed (owner said the other test was done): `charts/scripts/poc_p4_run.py`, real `understand.py` + qwen3:14b, `OLLAMA_THINK=false`, 45 calls, median 2.0 s. A 15/15, B baseline 15/15, C student+pie 5/5 student intent, D 0/10 curriculum to the student path. One run per question. Result: `charts/POC4-result.md`.
- P5 run (measurement only): `charts/scripts/poc_p5_run.py`, 10 two-turn conversations with real answers from the :8000 server (ORCH_API_KEY read from .env, not logged). Follow-up reaches a class intent 2/10 (answer as is) and 6/10 (with a vega-lite block after the summary, single run); standard-named follow-ups 0/3. Run 1 had a flaw (Physics (5) and Engineering Design (4) asked without teacher, 4 answers were clarify questions), kept as `charts/POC5-raw-run1-clarify.json`, rerun with teachers. Result: `charts/POC5-result.md`.
- P6 run and passed (owner: "P6 진행해줘"): `charts/scripts/poc_e2e_server.py` wraps the real pipeline inside the script (no product file changed): a pie request on a class answer inserts a Vega-Lite chart between the summary and the table; numbers come from the `students by band` facts of the cited rows. API checks on :8001 (`poc_p6_run.py`): 6 of 6 as expected, 10 pies equal the Details facts, builder 0.74-0.84 ms, plain questions unchanged, a 4-turn conversation sent 18,706 of 20,000 characters. Screens in Open WebUI (real :8000 server stopped twice and restored both times, `/readyz` ready, `OLLAMA_THINK=false`; POC chats deleted): the single pie reads in light and dark; the 6-pie facet was a builder flaw (columns inside the facet were ignored, no counts) and was fixed and re-checked. Open: pie order differs from the table, 6-pie cap dropped one of 7 cited standards, earlier-code standards get a separate pie. Result: `charts/POC6-result.md`. Raw files: `charts/POC6-raw.json`, `POC6-raw-run1-old-facet.json`.
- All six POCs are done. Next: owner decisions, then the formal plan (`ecc:planner`) before any product code.

#### 2026-12-06 ~16:10 — 51-case gate on the merged code (`33dece1`)
- Ran the same cases, asker, metrics and compare as `scripts/run_evals.py` (wrapper with live progress: `LearningCommonsRAG-scratch/gate51/run_gate.py`, page on :8766) against the real server :8000 (started 15:50, after the merged files changed at 15:32, so it runs the merged code). 383 s, Ollama otherwise idle.
- Result: 51/51 passed; pass_rate, status_accuracy, target_accuracy, grounding_rate, mean_recall_near, cites_target_rate all 1.0; errors 0; latency p50 7.4 s, p95 12.5 s (baseline 7.4 / 21.5 s). No regression, `evals/baseline.json` untouched.
- The gate is mostly KG-path cases; the student path is covered by C3 (above) and the unit tests (983).

#### 2026-12-06 ~16:20 — Real Open WebUI timing on the merged code, helpers off
- Script `LearningCommonsRAG-scratch/ui-merged/ui_merged.cjs` (headless Chrome, new chat per question; reads the helper settings, never changes them; all three were off). Part 1: the same 10 questions one after another (2 s gap). Part 2: 3 pairs of questions sent at the same moment (two teachers at once). Page was on :8766. Test chats deleted afterwards. Ollama otherwise idle.
- Part 1: mean 16.2 s, range 11.8-21.8 s (yesterday, same questions, merged code NOT yet in: mean 12.7 s, range 9.8-16.1 s). Part 2: mean 23.1 s, range 14.7-31.1 s; in each pair the slower answer took 1.3-2.4x the time of the same question alone. No timeouts. Highest single time 31.1 s; the 43-54 s of 2026-12-05 did not appear.
- Langfuse: 16 messages -> 16 server requests, so no helper requests reach the server. Mean pipeline time 15.7 s vs 12.2 s yesterday.
- Why slower than yesterday: every LLM step is 25-30% slower, including Understand (2.45 -> 3.05 s), which the merge did not touch; answer lengths are about the same (3 of 10 differ more than 10%). That points to a slower Ollama (heat, memory, other load), not the merged code. Not proven: no back-to-back run of old and new code on the same minute.
- Answers differ from yesterday's in 9 of 10 questions (expected: reteach prompt line and stricter checks are in the merge; run-to-run variation alone was 2 of 10 before). Not read for quality here.

#### 2026-12-06 — Charts in chat: build plan (v1, band pie)
- Read all six POC results and the POC plan, grounded the plan in the code (`layout.fold`, `ReplyParts`, `student/verify._reply`, `table._BUILDERS`, `api.prepare`, `Pipeline.run`), asked the owner eight questions and wrote `charts/chart-build-plan.md` (KO). No product code changed.
- Owner decisions: no follow-up requests in v1; cap 9 pies; strip chart blocks from earlier assistant messages (limit stays 20,000; raising it is a separate item); normal answer plus one fixed line when no chart can be drawn; POC colors; earlier-code standards drawn like the table; flag `ORCH_CHARTS` default off.
- Plan: three new modules (`orchestrator/chart_request.py`, `orchestrator/student/chart.py`, `orchestrator/charts.py`), small edits in `state.py`, `layout.py`, `graph.py`, `api.py`, `wiring.py`, `table.py`, `settings.py`; steps T0-T6 tests first; checks V1-V8 with pass rules fixed in advance (flag off = identical reply, 51-case gate, 10 live questions with 0 number mismatches, screens, C1, C3, four reviewers).
- Waiting on the owner: plan approval, the fixed texts (section 5), the rule for a summary that cites no standard, who builds and the branch.

#### 2026-12-06 — Archify slide diagram "Where did that number come from?" (docs only)
- Owner asked for a 16:9 left-to-right data-flow slide: Teacher's question -> Class records -> Code calculates the numbers (strongest emphasis) -> Local model -> Answer with sources ("The teacher can check the source row."). Local processing = the three middle steps.
- Output `docs/archify-diagrams/where-did-the-number-come-from.html` (untracked). Archify finalize passed all gates (viewBox 1080x608, showcase). Checked in headless Chrome at 1920x1080.
- Limits found: dataflow has no group box, so "Local processing" is shown as the stage headers over the three steps (node tags do not render). Archify fixes its label size (about 14 px on a 1080p screen), so it is not the large room-size text the owner asked for; the desktop readability gate caps the viewBox at 1085 wide. Larger text needs a slide-native build.
- Flow diagram of the planned chart feature drawn with Archify: `docs/archify-diagrams/chart-pie-flow.html` (candidate `chart-pie-flow.candidate.json`; finalize gates passed, looked at in headless Chrome in dark mode).

#### 2026-12-06 — Charts in chat built (v1 mastery-band pie), flag off by default
- Branch `feat/charts-in-chat` from `33dece1`, nothing committed. TDD: tests first (RED: module missing), then code (GREEN). Files: `orchestrator/chart_request.py`, `orchestrator/charts.py`, `orchestrator/student/chart.py`, `tests/fixtures/chart_request_sets.json` (P3 sentence sets, 68 pie / 18 other / 136 none), edits to `graph.py`, `layout.py`, `state.py`, `messages.py`, `api.py`, `wiring.py`, `student/table.py` (`code_of` public), `common/settings.py`, `.env.example`; 4 eval candidates appended to `evals/student_candidates.jsonl` (`reviewed=false`).
- Decisions taken from the plan defaults (owner said "start building"): fixed texts as in plan section 5; no standard cited -> all standards of the class; `Pipeline(charts=True)` without the fold raises `ConfigError`; the "name the class" note is skipped when the teacher named a class and the answer failed; the detector's filter expression uses `!== 0` so the block holds no `>`.
- Fixed on the way: a closing fence is "```" alone on its line, so the next block's "```vega-lite" is not read as a closer.
- Full suite and ruff pass. ECC reviewers (python, rag-pipeline, fastapi, security) dispatched; V3-V7 live checks still to do.
- Reviews done (python, rag-pipeline, fastapi, security): fixed notes leaking onto standards answers (now student path only), earlier-code name match, cap counted undrawable rows, param renamed `charts_enabled`; left as is: the student-task filter can ignore "grades students get" requests (fail-safe), no raw-size guard before `strip_blocks` (linear, body size was already unbounded). Suite and ruff pass.
- Owner decision: no standard cited -> no chart + fixed note (tests first, then `charts._standard_rows` returns only cited rows). `.env` ORCH_CHARTS=true, real server restarted on the branch code. 51-case gate (V3): 51/51, all metrics 1.0, errors 0, p50 6.655 s, p95 12.724 s. Next: V4, V5, V6, V7 one at a time (one Ollama).

## 2026-12-06 — Charts V4 (10 real questions)
- Real server :8000 with ORCH_CHARTS=true, script in the session scratchpad. a/b/c/j-like pie requests: 1, 7, 3 pies, 0 mismatches against the same answer's `students by band` facts, pie order = table order. Student pie request and bar request got their fixed notes; "pie chart before reading" (general) and the plain class question had no chart words; a pie request with no class and a standard from another state returned the normal clarify. "Every standard" question: claim check refused the summary, so no chart and no note (as designed).
- V6 long chat (8 identical pie questions with echoed history): chart blocks are stripped before counting; 413 at turn 6 from the old 20,000-char limit (about 4,300 chars per reply without the pie). V7: C1 14/15 PASS (curriculum misroutes 0), C3 PASS (model text shown 40/40, replaced 0, refused 0, planted wrong number refused 40/40, median 7.8 s, max 15.0 s). These two scripts call synthesize_student directly, so they are a regression check, not a chart test. Left: V5 screenshots.
- V5 (Open WebUI, headless Chrome, light and dark, 5 questions each): 1, 3 and 7 pies render, order equals the table, no raw Vega JSON left in the final message, student and bar notes show correctly. While the answer was streaming, the raw ```vega-lite text was visible in 4 of the 6 chart runs (sampled every 0.33 s). Screenshots: `charts/screenshots/v5-*.png`, numbers in `v5-observations.json`. Owner still has to approve the screenshots.

## 2026-12-06 — Demo video plan (NVAI student performance + graph clip, about 28 s)
- Docs only, no code: `docs/presentation/nvai-student-graph-demo-video-plan-2026-12-06.md` (cut list, 3 verified question forms, recording setup, risks, 5 owner decisions). Nothing recorded yet. Key finding: the built pie is class-level, a student question gets no chart, so the script word "student" vs the screen needs owner decision 1.

## 2026-12-06 — vLLM switch: probe and build plan (no product code changed)
- Owner goal: a clone of the pushed repo runs on vLLM (same or another computer) instead of Ollama by changing `.env` only. Today that is not possible: `common/ollama_client.py` is the only model client and speaks Ollama's own `/api/chat`, `/api/embed`, `/api/tags`. The pipeline itself uses only `ChatModel.chat` and `Embedder.embed`.
- Probe (one question, real Understand prompt and schema, Ollama on the Mac): `/api/chat` 4.2 s; OpenAI-style `/v1/chat/completions` with `response_format` json_schema 14.7 s without a think-off field and 2.2 s with `reasoning_effort: "none"`; the same JSON all three times. Ollama runs `qwen3:14b` Q4_K_M with a 4,096-token window (`/api/ps`).
- Plan written: `docs/vllm-switch-plan.md` (Korean, v1, waits for approval). New `common/openai_client.py` and `common/model_clients.py`, backend chosen per chat and per embedding by `.env` (default Ollama), server-specific fields in `CHAT_API_EXTRA_BODY`; small edits in `orchestrator/wiring.py`, three scripts, one live test. Checks V1-V8 with pass rules fixed in advance (V1-V3 on the Mac without vLLM). Five owner decisions in section 9.

## 2026-12-06 — vLLM backend built and committed (`7ee5753`, branch `feat/model-backend`, not pushed, not merged)
- Built per `docs/vllm-switch-plan.md` (results in its section 11): `common/openai_client.py`, `common/model_clients.py`, backend chosen by `CHAT_BACKEND` / `EMBED_BACKEND`, guide `docs/vllm-setup.md`. Reviews: `ecc:python-reviewer`, `ecc:security-reviewer` (no CRITICAL/HIGH; fixes applied, incl. refusing plain http to another machine unless `CHAT_API_ALLOW_PLAINTEXT=true`).
- Mac checks pass: default backend gate 51/51; new client on Ollama `/v1` gate 51/51, C1 14/15, C3 PASS.
- Spark vLLM (`qwen3.6-35b-a3b`, v0.20.1, reached directly on the LAN; SSH `spark` needs a password so no tunnel): small check passes (think off via `chat_template_kwargs.enable_thinking=false`: 26.1 s -> 1.9 s); clone test passes; **gate FAILS 50/51 (`variant-02`: the model copies the period after the code, `5.NF.A.1.`) and C3 FAILS (many more fallbacks and refusals than qwen3:14b; planted wrong number still refused 40/40)**. So the connection works; switching to this model is not approved by the checks. Not merged into master.
- Uncommitted: `Makefile` (`make setup` now installs `.[dev,orchestrator,students]`), a paragraph in `docs/vllm-setup.md`, the results in the plan. V6 (concurrent timing) not run.

## 2026-12-06 (night) — Student summary prompt for the Spark model: two candidates, checked on Ollama only
- Owner: work on the Synthesize prompt for the Spark model first. Read the 40 Spark drafts of V5 and sorted the 16 failures: range sentences across standards 6, citation number used as a sentence counter or off by one 5, trend word against the record 2, invented number 1, mistyped code 1, class-name digit under [1] 1.
- Candidates (NOT in product code; text files + a runner in `/Users/yunwesth/LearningCommonsRAG-scratch/vllm-check-2026-12-06/prompt/`): three added rules in `SYSTEM` (citation = the evidence line's own number; one standard per sentence with a number, no ranges; trend word from the 'change since' line). A = rules + "Name at most four standards, one per sentence." at the end of the user message; B = rules only.
- Ollama `qwen3:14b`, real C3 with the prompt swapped: A PASS (shown 38/40, replaced 2, refused 0), B PASS (38/40, 1, 1); planted wrong number refused 40/40 and notes 40/40 in both; current prompt was 37/1/2. A named the weakest standard in the class summary 6/10 times (current 9/10, B 9/10; not a pass rule, small sample).
- Token budget: the longest prompt (student progress) is 3,477 tokens on Ollama (window 4,096), 3,601 with the candidate.
- **Not verified on the Spark model:** the Mac was on another network and the Spark's Tailscale node is offline (46 days, key expired). Next: run B then A on the Spark (commands in `docs/vllm-switch-plan.md` section 12.4), then tests first, the prompt edit, review, C3 + gate on both backends. The gate was not rerun (no product code changed).
- Committed and pushed the leftovers on `feat/model-backend`: `Makefile` (`make setup` installs every dependency group), `docs/vllm-setup.md`, plan results (sections 11 and 12), journal. Not merged into `master`.
