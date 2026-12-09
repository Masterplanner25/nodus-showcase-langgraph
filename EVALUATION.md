# Evaluation: dynamic topology in LangGraph and in Nodus

`langgraph_flow.nd` makes the case that Nodus expresses a graph's **topology as syntax**.
This is about the *dynamic* parts LangGraph is known for: routing, cycles, and reducers.
Every Nodus claim here is run by `topology_demo.py` and checked by `test_showcase.py`,
against nodus-lang 6.5.0.

## Conditional routing

LangGraph adds a conditional edge: a router function returns a key, and a map from keys
to nodes says which one runs. The others do not.

Nodus puts the condition on the step it guards (`route_flow.nd`):

```
step billing after classify when reached("billing") { ... }
step technical after classify when reached("technical") { ... }
```

Same outcome, in one graph. The un-taken steps are reported as `skipped`. The guard is a
restricted predicate over checkpoint labels, not a general expression, and that is what
lets the compiler refuse a label nothing records. The cost is that the routing step has to
record a checkpoint per branch, and a step that rejoins the branches has to say
`on: ["completed", "skipped"]`.

For choosing between whole sub-pipelines, a step picks a nested workflow with `match`
(`compose_flow.nd`).

## Loops

LangGraph draws a cycle: a back-edge in the graph, bounded by `recursion_limit`.

Nodus's `after` graph is acyclic, and refuses a back-edge when the graph is built. A loop
is a `goal` (`revise_loop.nd`):

```
goal good_draft over refine {
    until reached("good_enough")
    budget { max_iterations: 5 }
}
```

Each pass resumes from the last checkpoint with its `state` intact. The stopping condition
and the bound are declared together, and running out of budget is an error. The cost is
that the loop is not visible as an edge, and `goal … over …` is Experimental.

## Reducers

LangGraph annotates a state channel with a reducer so parallel branches can both write it.

Nodus puts the policy on the state cell (`reducer_flow.nd`): `merge: "append"`, `"sum"`,
`"union"`, `"once"` or `"any"`. `+=` contributes. A plain `=` on such a cell, or a step
that reads it without waiting for every contributor, is refused before anything runs.
LangGraph takes any function as a reducer; Nodus has this fixed set.

## What each model keeps

| Axis | LangGraph | Nodus |
|---|---|---|
| Fan-out / fan-in | 7 `add_edge` calls | `step m after a, b` — **reads more directly** |
| Routing | router function + edge map | `when` on the guarded step — **checked at compile time** |
| Loops | a cycle — **visible in the graph** | a `goal` with a mandatory budget |
| Reducers | any function — **more flexible** | a fixed set, with misuse refused early |
| Durability and replay | **not compared here** | **not compared here** |

## History

The first version of this document said Nodus had no per-step guard, no loop beyond a
`while` in a step body, and no reducers, so routing had to be done by composition. That was
accurate for Nodus 4.x in July 2026. `when`, `goal … over …` and `merge:` came later.
