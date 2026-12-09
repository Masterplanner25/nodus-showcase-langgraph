# Next steps

Done: the static graph, real-model nodes, routing, loops and reducers, all runnable.

- **A live run against a paid provider.** Nobody has recorded a run with a key.
- **Branches that really overlap.** The node functions are synchronous, so the fan-out
  takes turns. `agent_call_async`, as in nodus-showcase-metagpt, would change that.
- **Durability.** Crash recovery and replay are deliberately out of scope. A comparison
  needs LangGraph actually run beside it, not read about.

## Scope to preserve

`langgraph_flow.nd` is the deliverable: a graph's topology as declarative syntax. Keep each
claim about either framework checkable, and re-check the Nodus ones against the current
release: several here went stale once (`EVALUATION.md`, History).
