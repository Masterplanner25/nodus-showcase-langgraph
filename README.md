# Showcase: a LangGraph StateGraph, as Nodus workflow syntax (graph-as-syntax)

A small, **runnable** demonstration that Nodus's workflow DSL expresses a
LangGraph-style node/edge graph as **declarative syntax** — where the dependency
topology *is* the code — instead of imperative `add_node` / `add_edge` builder
calls. A showcase, not a product.

> Scope, stated up front: this is about **readability/expressiveness**, not
> durability. LangGraph's channel-state + reducer + pending-writes replay engine
> is a *more rigorous* crash-consistency-of-state story than Nodus's snapshot
> model (`Nodus_Strict_Ecosystem_Coverage.md` #9). This showcase deliberately
> picks the axis Nodus wins — how the graph reads.

---

## The contrast in one screen

A fan-out / fan-in graph: `classify` → (`sentiment`, `keywords` in parallel) →
`merge` → `respond`.

**LangGraph** (`langgraph/graph/state.py` builder API) — 5 nodes + 7 edges as
separate imperative statements, topology scattered across string-keyed calls:

```python
g = StateGraph(State)
g.add_node("classify", classify)
g.add_node("sentiment", sentiment)
g.add_node("keywords", keywords)
g.add_node("merge", merge)
g.add_node("respond", respond)
g.add_edge(START, "classify")
g.add_edge("classify", "sentiment")
g.add_edge("classify", "keywords")
g.add_edge("sentiment", "merge")     # fan-in edge 1
g.add_edge("keywords", "merge")      # fan-in edge 2
g.add_edge("merge", "respond")
g.add_edge("respond", END)
app = g.compile()
```

**Nodus** (`langgraph_flow.nd`) — the edges are inline; the graph reads top-to-bottom:

```
workflow analyze {
    step classify { ... }
    step sentiment after classify { ... }          // fan-out
    step keywords after classify { ... }            // fan-out
    step merge after sentiment, keywords { ... }     // fan-in — both branches
    step respond after merge {
        if (sentiment == "negative") { priority = "high" }   // routing = plain `if`
    }
}
```

The fan-in (`merge after sentiment, keywords`) is a single clause; in LangGraph it
is two `add_edge` calls you must read together to see. Conditional routing is an
ordinary `if`, not an `add_conditional_edges(node, route_fn, {...})` indirection
with a separate router function and a string-keyed edge map.

### Run it (no API key needed)

```powershell
cd C:\codev\nodus-showcase-langgraph
PYTHONPATH="C:/dev/Coding Language/src" "C:/dev/Coding Language/.venv/Scripts/python.exe" host.py
```

```
graph ran; fan-in at 'merge' waited for both branches
nodes -> {"classify": "technical", "sentiment": "negative", "keywords": [...],
          "merge": "kind=technical, sentiment=negative, ...", "respond": "high"}
failed -> []
```

The node implementations are deterministic (no LLM), so it always produces the
same `output/report.txt`: `[high] kind=technical, sentiment=negative, keywords=[...]`.

**Real model (wired, optional):** set a provider env var and the `classify` +
`sentiment` NODES become LLM-backed (one-word answers) via `nodus-llm`; the graph
is unchanged. `pip install anthropic; $env:ANTHROPIC_API_KEY="..."; python host.py`.
`LG_MOCK=1` forces deterministic. (LangGraph nodes are deterministic by design,
so this is optional — the showcase is about graph syntax, not the model.)

---

## Mapping

| LangGraph | Nodus (`langgraph_flow.nd`) | Note |
|---|---|---|
| `StateGraph(State)` + `compile()` | `workflow analyze { ... }` | The graph is a declaration, not a built object |
| `add_node("x", fn)` | `step x { ... }` | Node = step; body is the work |
| `add_edge("a", "b")` | `step b after a` | Edge = an `after` clause |
| fan-in: `add_edge("a","m"); add_edge("b","m")` | `step m after a, b` | One clause, both deps |
| `add_conditional_edges(...)` (leaf) | in-step `match` dispatch (`route_flow.nd`) | Routing as language-native control flow, no router-fn indirection |
| `add_conditional_edges(...)` (skip a sub-pipeline) | `match` → `run_workflow(sub)` (`compose_flow.nd`) | Composition: pick which nested DAG runs; the other never executes ([EVALUATION.md](EVALUATION.md)) |
| cyclic `add_edge("revise","generate")` | bounded `while` (± `run_workflow` per pass) (`revise_loop.nd`) | Iteration by loop/composition, not a back-edge ([EVALUATION.md](EVALUATION.md)) |
| State channels / reducers | `std:memory` put/get across steps | **Not** LangGraph's reducer-mediated channels — see caveat |
| `app.invoke(state)` | `run_workflow(analyze)` → result map | Per-node returns available as data |

---

## Dynamic topology: a different model, not a gap (`topology_demo.py` + `EVALUATION.md`)

LangGraph's dynamic topology (conditional routing, cycles) lives as edges in **one
flat graph**. Nodus expresses the same behavior by **composition**: language-native
control flow (`match`/`while`) chooses which nested workflow runs, and each nested
workflow is a real DAG. Both are demonstrated runnably:

```powershell
PYTHONPATH="C:/dev/Coding Language/src" "C:/dev/Coding Language/.venv/Scripts/python.exe" topology_demo.py
```

It shows routing (`route_flow.nd` leaf `match`; `compose_flow.nd` `match` →
`run_workflow` picking one sub-pipeline) and iteration (`revise_loop.nd` bounded
`while`; `while` → `run_workflow` per pass), plus the two things that follow from
Nodus using a *single* workflow as a static DAG: sibling steps in one workflow all
run (no per-step guard), and a cyclic `after` edge in one workflow is rejected
(`Dependency cycle detected: …`) — which is *why* you skip/iterate by composition.
The honest residual trade-off (one flat graph to visualize/replay; orchestrating
control flow isn't a checkpointed node) and code citations are in
**[EVALUATION.md](EVALUATION.md)**.

---

## Honest caveats (per `Nodus_Strict_Ecosystem_Coverage.md`)

- **This is the readability axis only.** Nodus's `after` graph is a static DAG run
  by a cooperative scheduler with snapshot checkpoints. It does **not** match
  LangGraph's durable state-channel / reducer / pending-writes-replay model (#9/#10).
  For crash-consistency of in-flight state, LangGraph is ahead — that's why this
  slice avoids that comparison.
- **State sharing is `std:memory`** (process-local KV, #18), not reducer-mediated
  channel writes. Concurrent fan-out branches here don't write the same key, so
  there's no merge-conflict story to model.
- **A single workflow is a static, acyclic DAG.** Within one `workflow`/`goal` there
  is no per-step guard (all declared steps run) and no cyclic edge (a back-edge is
  rejected). That is not a routing/iteration gap — those are done by **composition**
  (`match`/`while` picking nested workflows; see the section above and EVALUATION.md).
  What LangGraph's flat graph keeps that Nodus's composition gives up: one graph to
  visualize/replay as a unit, and the orchestrating control flow being a checkpointed
  node rather than step-body code.

## Files

| File | What |
|---|---|
| `langgraph_flow.nd` | The Nodus workflow — fan-out/fan-in graph + conditional routing. The artifact (unchanged). |
| `host.py` | Embedding harness: deterministic (or real-LLM) node implementations, runs the graph. |
| `route_flow.nd` | Conditional routing to leaf handlers via in-step `match`. |
| `compose_flow.nd` | Conditional *sub-pipeline* selection via `match` → `run_workflow` (composition). |
| `revise_loop.nd` | Iterative refinement as a bounded in-step `while`. |
| `topology_demo.py` | Runs the routing + iteration examples and shows the flat-graph-vs-composition trade-off. |
| `EVALUATION.md` | Findings: LangGraph's flat graph vs Nodus's composition, with code citations + trade-offs. |
| `NEXT_STEPS.md` | Status + remaining scope. |
| `output/` | `report.txt` and per-demo reports (created on run). |
