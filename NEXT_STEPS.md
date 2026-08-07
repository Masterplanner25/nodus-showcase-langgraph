# Next steps (tracked): LangGraph slice

**Status:** Steps 1–3 DONE. Real-LLM nodes wired; dynamic topology (conditional
routing, iteration) shown runnably as **composition** — LangGraph's flat-graph
edges vs Nodus's control-flow-picks-nested-DAGs (`route_flow.nd`, `compose_flow.nd`,
`revise_loop.nd`, `topology_demo.py`), written up honestly in `EVALUATION.md` (an
earlier draft overstated these as capability gaps; corrected to a model difference).
`langgraph_flow.nd` is unchanged. Remaining: durability is deliberately out of scope
(§4). One enhancement surfaced and filed: build-time cycle detection
([Nodus #323](https://github.com/Masterplanner25/Nodus/issues/323)).

## 1. Real LLM nodes (`nodus-llm`) — ✅ DONE (classify + sentiment)
`host.py` makes the `classify` and `sentiment` NODES LLM-backed (one-word
answers) when a provider env var is set, else deterministic (via the shared
`llm_provider.py`); `LG_MOCK=1` forces deterministic. `langgraph_flow.nd` is
unchanged — only the node implementations swap. `keywords` stays deterministic.
Run real: `pip install anthropic; $env:ANTHROPIC_API_KEY="..."; python host.py`.

## 2. Conditional routing — ✅ DONE (composition, not a gap)
Routing is language-native control flow at two granularities: leaf handlers via
in-step `match` (`route_flow.nd`), and whole sub-pipelines via `match` →
`run_workflow` (`compose_flow.nd`) — only the selected nested DAG runs (verified,
`topology_demo.py` §1). Within a *single* workflow there is no per-step guard, so
sibling steps all run (`topology_demo.py` §3a); that's *why* selection is done by
composition. (Confirmed the **Goal DSL is identical to the workflow DSL** — no
second-DSL dynamism.) Corrected framing (was overstated as a gap): see
`EVALUATION.md`.

## 3. Iterative refinement — ✅ DONE (composition, not a gap)
Iteration is control flow: a bounded `while` for leaf iteration (`revise_loop.nd`),
or `while` → `run_workflow` when each pass should be a real sub-DAG
(`topology_demo.py` §2). A literal cyclic `after` edge *within one workflow* is
rejected (`Dependency cycle detected: …`) — which is why you loop/compose instead.
That late (runtime, not build-time) detection is filed as a DX enhancement
[Nodus #323](https://github.com/Masterplanner25/Nodus/issues/323). Honest residual
trade-off vs LangGraph's flat cyclic graph (unified view/replay; control-flow-as-node)
in `EVALUATION.md`.

## 4. Where to STOP claiming parity (durability)
Do **not** extend this showcase toward durable execution / interrupt-resume.
LangGraph's channel-state + reducer + pending-writes mid-superstep replay is more
rigorous than Nodus's snapshot model (#9/#10). If durability is the topic, the
honest answer is "LangGraph is ahead at the execution-core level" — keep this
showcase scoped to readability.

## 5. Scope to preserve
`langgraph_flow.nd` is the deliverable: the graph topology as declarative syntax.
Only the node implementations (host) and optional new examples (cycle, conditional
selection) get added — and each new claim must stay honest about the durability
boundary.
