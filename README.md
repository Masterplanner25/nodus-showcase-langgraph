# Showcase: a LangGraph StateGraph, as Nodus workflow syntax (graph-as-syntax)

A small, **runnable** demonstration that Nodus's workflow DSL expresses a
LangGraph-style node/edge graph as **declarative syntax** — where the dependency
topology *is* the code — instead of imperative `add_node` / `add_edge` builder
calls. A showcase, not a product.

> Scope, stated up front: this is about **how the graph reads**, not durability.
> LangGraph's checkpointing and replay of channel state is a deeper story than this
> showcase compares.

---

## The contrast in one screen

A fan-out / fan-in graph: `classify` → (`sentiment`, `keywords`) →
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
    step sentiment after classify { ... }                 // fan-out
    step keywords after classify { ... }                  // fan-out
    step merge after classify, sentiment, keywords {      // fan-in — both branches
        return "kind=\(classify), sentiment=\(sentiment), keywords=\(keywords)"
    }
    step respond after merge, sentiment { ... }
}
```

The fan-in is a single clause; in LangGraph it is two `add_edge` calls you must read
together to see. **An edge also carries data**: inside `merge`, `sentiment` is what the
`sentiment` step returned, and a step can read only what it declared.

### Run it (no API key needed)

Python 3.10 or newer.

```bash
git clone https://github.com/Masterplanner25/nodus-showcase-langgraph.git
cd nodus-showcase-langgraph
pip install -r requirements.txt
python host.py
```

```
[mode] DETERMINISTIC (no API key)
graph ran; fan-in at 'merge' waited for both branches
nodes -> {"classify": "technical", "sentiment": "negative", "keywords": [...],
          "merge": "kind=technical, sentiment=negative, ...", "respond": "high"}
```

The node implementations are deterministic (no LLM), so it always produces the
same `output/report.txt`: `[high] kind=technical, sentiment=negative, keywords=[...]`.

**Real model (wired, optional):** set `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or
`LLM_BASE_URL` for an OpenAI-compatible endpoint, and the `classify` and `sentiment`
nodes call a real model through `nodus-llm`; the graph is unchanged. Install the matching
provider first (Python 3.11 or newer; 0.3.0 or newer for Claude):

```bash
pip install "nodus-llm[anthropic]>=0.3.0"   # or "nodus-llm[openai]"
```

`LG_MOCK=1` forces the deterministic nodes.

---

## Mapping

| LangGraph | Nodus | Note |
|---|---|---|
| `StateGraph(State)` + `compile()` | `workflow analyze { ... }` | The graph is a declaration, not a built object |
| `add_node("x", fn)` | `step x { ... }` | Node = step; body is the work |
| `add_edge("a", "b")` | `step b after a` | Edge = an `after` clause, which also carries `a`'s value |
| fan-in: `add_edge("a","m"); add_edge("b","m")` | `step m after a, b` | One clause, both deps |
| `add_conditional_edges(...)` | `step x after a when reached("label")` (`route_flow.nd`) | The condition is on the step it guards; the others are `skipped` |
| conditional *sub-pipeline* | `match` → `run_workflow(sub)` (`compose_flow.nd`) | The un-taken workflow never runs |
| a cycle: `add_edge("revise","generate")` | `goal … over … { until … budget … }` (`revise_loop.nd`) | A bounded loop, not a back-edge |
| a state channel with a reducer | `state x = [] with { merge: "append" }` (`reducer_flow.nd`) | Misuse is refused before the run |
| `app.invoke(state)` | `run_workflow(analyze)` → result map | Per-node returns available as data |

---

## Routing, loops and reducers (`topology_demo.py`)

```bash
python topology_demo.py
```
```
Conditional routing  (LangGraph: add_conditional_edges)
-------------------------------------------------------
routed: {"classify": "completed", "billing": "skipped", "technical": "completed", "general": "skipped", "reply": "completed"}
reply: Escalated to engineering; workaround attached.
routed 'technical' -> ran subgraph steps: {"reproduce": "reproduced", "escalate": "escalated"}
only one pipeline ran: ['tech.reproduce', 'tech.escalate']

Revise until good enough  (LangGraph: a cycle)
----------------------------------------------
good enough after 3 pass(es); score 80

Parallel branches writing the same state  (LangGraph: a reducer)
----------------------------------------------------------------
both branches landed: 2 notes, score 3

Where the models differ: no cyclic edge
---------------------------------------
Dependency cycle detected: generate -> revise -> generate
```

What each model keeps and gives up is in **[EVALUATION.md](EVALUATION.md)**.

---

## Honest caveats

- **Readability only.** This does not compare crash recovery, replay, or scale.
- **No cyclic edges.** A loop is a `goal` or a `while`, so it does not appear as an edge
  in the graph. `goal … over …` is marked Experimental in Nodus.
- **The fan-out is structural here.** Nodus runs one coroutine at a time, and these node
  functions are synchronous, so the two branches take turns.
  [nodus-showcase-metagpt](https://github.com/Masterplanner25/nodus-showcase-metagpt)
  shows branches that really overlap.

## Files

| File | What |
|---|---|
| `langgraph_flow.nd` | The Nodus workflow — the fan-out/fan-in graph. The artifact. |
| `host.py` | Embedding harness: deterministic (or real-LLM) node implementations, runs the graph. |
| `route_flow.nd` | Conditional routing: `when` guards. |
| `compose_flow.nd` | Conditional *sub-pipeline* selection: `match` → `run_workflow`. |
| `revise_loop.nd` | Iterative refinement: a `goal` with a budget. |
| `reducer_flow.nd` | Parallel branches contributing to one state cell. |
| `topology_demo.py` | Runs the four flows above. |
| `test_showcase.py` | Runs both demos and checks what they print. CI runs it. |
| `EVALUATION.md` | LangGraph's model against Nodus's, with the trade-offs. |
| `output/` | `report.txt` (created on run). |

## Contributing and license

See [CONTRIBUTING.md](CONTRIBUTING.md), and [SECURITY.md](SECURITY.md) to report a
vulnerability. MIT, see [LICENSE](LICENSE).
