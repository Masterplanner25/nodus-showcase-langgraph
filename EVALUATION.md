# Evaluation: dynamic topology — LangGraph's flat graph vs Nodus's composition

The main showcase (`langgraph_flow.nd`) makes the case that Nodus expresses graph
**topology as syntax** — fan-out/fan-in reads straight off the page. This document
is the honest companion: how Nodus expresses the *dynamic* topology LangGraph is
known for — **conditional routing** and **iterative cycles**.

**Bottom line: it's a different model, not a missing capability.** LangGraph puts
routing and cycles as edges inside **one flat graph** (`add_conditional_edges`,
back-edges). Nodus expresses the same behavior by **composition**: ordinary control
flow (`match`/`while`) chooses which nested workflow runs, and each nested workflow
is a real DAG. For **leaf** routing/iteration it's plain in-step control flow; for
whole **sub-pipelines** it's `run_workflow` on a sub-workflow. Both are shown
runnably in `topology_demo.py`.

Run the demonstrations:

```powershell
PYTHONPATH="C:/dev/Coding Language/src" "C:/dev/Coding Language/.venv/Scripts/python.exe" topology_demo.py
```

---

## Conditional routing

**LangGraph** routes with a conditional edge inside one graph; only the chosen node
runs:

```python
g.add_conditional_edges("classify", route_fn,
    {"billing": "billing_h", "technical": "technical_h", "general": "general_h"})
```

**Nodus** does routing as control flow, at two granularities:

- **Leaf handlers** (`route_flow.nd`): dispatch with `match` inside a step; exactly
  one handler *function* runs.

  ```
  let reply = match memory.get("kind") {
      "billing"   => handle_billing(memory.get("text")),
      "technical" => handle_technical(memory.get("text")),
      _           => handle_general(memory.get("text")),
  }
  ```

- **Whole sub-pipelines** (`compose_flow.nd`): `match` picks which *sub-workflow* to
  run; the un-taken pipeline's steps never execute, and the chosen one is a real
  multi-step DAG.

  ```
  step dispatch after classify {
      let sub = match memory.get("kind") {
          "billing" => run_workflow(billing_pipeline),   // a real DAG
          _         => run_workflow(technical_pipeline),
      }
      return sub["steps"]
  }
  ```

  Verified (`topology_demo.py` §1): for a `technical` ticket only
  `['tech.reproduce', 'tech.escalate']` run — `billing_pipeline` is never invoked.

For leaf routing this is arguably *cleaner* than LangGraph — `match` is
language-native, with no separate router function plus string-keyed edge map. For
sub-pipelines you get the same "skip the other branch" outcome, by never calling it.

> Honest note — **within a single workflow, there is no per-step guard.** The step
> grammar is `step NAME [after …] [with {…}] BLOCK`; no `when`/condition clause
> exists (`src/nodus/frontend/parser.py:546-563`), so declaring `billing`,
> `technical`, `general` as siblings `after classify` runs **all three**
> (`topology_demo.py` §3a; `ready_tasks`, `src/nodus/orchestration/task_graph.py:716-723`).
> That is *why* conditional selection is done by composition (pick a sub-workflow),
> not by guarding steps inside one flat workflow.

---

## Iterative refinement

**LangGraph** models "revise until good enough" as a cycle in one graph:

```python
g.add_edge("revise", "generate")     # a back-edge — a real graph cycle
```

**Nodus** does iteration as control flow, at two granularities:

- **Leaf iteration** (`revise_loop.nd`): a bounded `while` inside one step.

  ```
  while (memory.get("score") < 80i && rounds < 3i) {
      memory.put("text", revise(memory.get("text")))
      memory.put("score", grade(memory.get("text")))
      rounds = rounds + 1i
  }
  ```

- **Sub-pipeline iteration** (`topology_demo.py` §2, inline): a `while` runs a
  sub-workflow each pass, so every iteration is a real sub-DAG.

  ```
  while (memory.get("score") < 80i && n < 5i) {
      run_workflow(revise_pass)   // revise_pass is a 2-step DAG
      n = n + 1i
  }
  ```

Same outcome as a LangGraph cycle (revise until good enough, with a bound), by loop
composition rather than a back-edge.

> Honest note — **within a single workflow, `after` must be acyclic.** A literal
> back-edge (`step generate after revise` + `step revise after generate`) is
> rejected at runtime with `workflow_error: "Dependency cycle detected: generate ->
> revise -> generate"` (`src/nodus/orchestration/task_graph.py:1253-1274`;
> `topology_demo.py` §3b). That is *why* iteration is a loop, not a cyclic edge.
> (Detected at runtime after the scheduler stalls, not at build time — filed as a
> DX enhancement, [Nodus #323](https://github.com/Masterplanner25/Nodus/issues/323).)

> Also note: `goal` and `workflow` are the same feature (shared grammar, lowering,
> and runner — `vm.py:1050-1055` vs `:1093-1098`); the Goal DSL adds no dynamic
> topology over the workflow DSL. Dynamism comes from composition, not from a
> second DSL.

---

## What each model keeps (the real trade-off)

Both express conditional and iterative topology. The difference is architectural,
and each side gives something up:

- **LangGraph — one flat graph.** All topology (including conditional and cyclic
  edges) lives in a single graph object. You get one thing to **visualize** and one
  thing to **durably replay** end-to-end; `recursion_limit` bounds cycles globally.
  The cost is indirection: routing is a separate router function + edge map, and a
  loop is a back-edge.
- **Nodus — hierarchical composition.** Routing/iteration are language-native
  control flow selecting nested DAGs; sub-workflows are modular and independently
  durable. The cost: there is **no single flat graph** to visualize or replay as one
  unit, and the orchestrating `match`/`while` lives in a **step body**, so it is not
  itself a first-class, checkpointed, resumable node — a crash mid-loop resumes that
  step as one unit (each sub-workflow checkpoints internally).

Caveat on the composition claim: nested `run_workflow` **works at execution** (all
patterns above are verified), but (a) it is not documented here as a blessed idiom,
and (b) checkpoint/**resume of nested workflows** has not been stress-tested — given
[#322](https://github.com/Masterplanner25/Nodus/issues/322), nested durability is a
separate open question.

---

## Verdict

| Axis | LangGraph | Nodus | Assessment |
|---|---|---|---|
| Fan-out / fan-in readability | 7 imperative `add_edge` calls | `step m after a, b` — topology as syntax | **Nodus** clearer |
| Conditional routing (leaf) | `add_conditional_edges` + router fn + map | in-step `match` | **Nodus** clearer (no indirection) |
| Conditional routing (sub-pipeline) | skip a node in the flat graph | `match` → `run_workflow` on a sub-DAG | **Even** — different model, same outcome |
| Iteration | back-edge cycle | `while` (± `run_workflow` per pass) | **Even** — different model, same outcome |
| One graph to visualize / replay as a unit | yes (flat graph) | no (composed sub-DAGs) | **LangGraph** |
| Orchestrating logic as a checkpointed node | yes (edges are graph state) | no (`match`/`while` in a step body) | **LangGraph** |
| Durable channel-state / replay | reducers + pending-writes replay | snapshot checkpoints (see main README) | **LangGraph** |

The original readability thesis stands. Corrected from an earlier draft: Nodus does
**not** lack conditional or iterative topology — it expresses them by composition
rather than as edges in a flat graph. The honest residual advantages for LangGraph
are the *unified flat graph* (single visualization/replay) and *durable state* — not
"Nodus can't route or loop."
