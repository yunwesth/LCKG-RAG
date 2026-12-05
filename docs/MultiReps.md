****tracker.html****
- Status tracker for LearningCommonsRAG, now in Korean (rewritten 2026-12-02): overall top-to-bottom picture with numbered steps, per-part stack table, foundation flowchart, roadmap, module dependencies, progress bars (32 of 33 items done) and checklist, extra-work table and analogy. Mermaid diagrams (color = entity, shape = kind, border = status).
https://claude.ai/artifact/MBUMTrxa3x2vmpzg6BZsrN

****phases-1-to-4.html****
- Phases 1 to 4 of LCKG-RAG: shape key, dependency map, roadmap, data-and-types flow, Resolve decision flow, sequence, inventory table, analogy and worked example. Color = layer (foundation, ingest, tools, orchestrator, LLM, graph); shape = kind (cylinder data, hexagon config, subroutine script, parallelogram API, stadium value, diamond decision, circle state, flag event).
https://claude.ai/artifact/Xx19Yv5qW5kCdZtKTWNC9z

****archify-diagrams/all-diagrams.html****
- Four Archify diagrams in English in one tabbed page: system architecture, question workflow with branches, sequence of one question, and the ingest dataflow (graph load and embedding). Drawn with the Archify repo (project rule, 2026-12-02). Local file: docs/archify-diagrams/all-diagrams.html.
https://claude.ai/artifact/X8fVRMZdR6LjDMfWqxQFb6

****archify-diagrams/rag-steps-detail.html****
- RAG steps in detail, eight Archify diagrams in English in one tabbed page, built from the real orchestrator and kg_tools code: pipeline with the follow-up branch, Understand, Resolve, Retrieve, tool calls (guard, read-only transaction, rank fusion), Synthesize, Verify (five ordered checks) and the follow-up memory sequence. Local file: docs/archify-diagrams/rag-steps-detail.html.
https://claude.ai/artifact/25EhYexz22kDXQm7Qeijhg

****archify-diagrams/student-analytics.html****
- Planned student analytics tool, two Archify diagrams in English in one tabbed page: full structure (existing KG path plus the planned student branch, student_tools and Postgres, marked "(planned)") and how the student tool answers a teacher (workflow with lanes for orchestrator, stops, student_tools and the KG link). Design diagrams: the student parts are not built yet. Candidates: docs/archify-diagrams/student-analytics-*.candidate.json. Not published as an artifact.

****archify-diagrams/understand-step.html****
- How the current Understand step works, one Archify workflow diagram in English, drawn from orchestrator/understand.py and the routing in graph.py: pick turns (user turns plus the last assistant turn, last 6, 1000 characters, defang), system prompt plus conversation, Ollama call with the JSON schema as format, pydantic parse (blank becomes null; invalid fails closed as unsupported), then the small-talk check routes to chat, everything else to Resolve. Candidate: docs/archify-diagrams/understand-step.candidate.json.
https://claude.ai/artifact/MrqydRBRuraWgWg37DiR3w

****archify-diagrams/student-understand-step.html****
- Proposed Understand step for the student analytics tool (planned, POC C1, not built), one Archify workflow diagram in English. Each part is marked added, modified or unchanged against today's Understand: same turn picking, defang and fail-closed parse, plus three new intents (section summary, student progress, reteach) and two name fields (section, student; copied as written, never guessed); student intents route to a new "Resolve who" step that matches the name in Postgres. Candidate: docs/archify-diagrams/student-understand-step.candidate.json.
https://claude.ai/artifact/QSTczLFmDkR4UVnUEkjmTX

****archify-diagrams/student-analytics-pocs.html****
- Student analytics POCs in one Archify workflow diagram in English: columns are the steps (1 read-only access; 2 data POCs and the C2 design; 3 model checks C1 + C3; 4 build; 5 demo C4 + D1 + D2; after the demo B1 + B2), lanes are the POC groups (A section, A student, A questions, C agent, D demo, B KG link), color is status (passed, design approved, not started, deferred). Each node's Explain text says what the POC tests and its result. Status as of 2026-12-04. Candidate: docs/archify-diagrams/student-analytics-pocs.candidate.json.
https://claude.ai/artifact/5TtrXdtmM83DMLN9HPGxUz

****archify-diagrams/c3-and-gate.html****
- How two tests worked, two Archify workflow diagrams in English on one tabbed page (tabs load c3-number-check.html and eval-gate-51.html). POC C3: live demo data -> real evidence builders -> synthesize_student 10 runs per question -> verify_student number and claim check, plus a planted wrong number on a copy of every draft; final run 7 results (38 shown, 1 code-written fallback, 1 refused, planted 40/40, notes 40/40 = PASS). 51-case gate: eval_set.jsonl -> HTTP to scripts.serve -> score each case -> compare 6 metrics with baseline.json (tolerance 0); run 1 failed on lesson-03 (lesson title shortened), run 2 all 1.0. Sources: docs/studentAnalytics/POC5-result.md, docs/studentAnalytics/scripts/poc_c3.py, evals/, scripts/run_evals.py. Candidates: docs/archify-diagrams/c3-number-check.candidate.json, eval-gate-51.candidate.json.
https://claude.ai/artifact/DBBiQvUbHpMR4ifDyaThrM

****archify-diagrams/framework-overview.html****
- The whole framework as of 2026-12-04, one Archify architecture diagram in English, drawn from the current code (orchestrator/graph.py, orchestrator/student/path.py, kg_tools/, student_tools/): Teacher (Open WebUI) -> Chat API (scripts.serve) with turn memory, the follow-up branch and Langfuse -> Understand, which routes to the KG path (Resolve, Retrieve, Synthesize, Verify -> kg_tools -> Neo4j) or the student path (Resolve who, Fetch analytics, Synthesize student, Verify student, plus the link_kg slot for B -> student_tools -> Postgres nv-live); Ollama for the LLM and embeddings; the 51-case eval gate asking over HTTP. Cards: two paths, status, safety rules, not yet done. Candidate: docs/archify-diagrams/framework-overview.candidate.json.
https://claude.ai/artifact/A7uoykSdTe3DQmPKDL5361
