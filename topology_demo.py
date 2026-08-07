"""
topology_demo.py — how Nodus expresses LangGraph's DYNAMIC topology (conditional
routing, cycles). The headline: it is a DIFFERENT MODEL, not a missing capability.

LangGraph puts routing and cycles as edges inside ONE flat graph
(add_conditional_edges, back-edges). Nodus expresses them by COMPOSITION: ordinary
control flow (`match`/`while`) chooses which nested workflow runs, and each nested
workflow is a real DAG. For leaf routing/iteration it's plain in-step control flow;
for whole sub-pipelines it's `run_workflow` on a sub-workflow.

The main deliverable `langgraph_flow.nd` (fan-out/fan-in readability) is unchanged.

Sections:
  1. Conditional routing  — leaf: `match` dispatch (route_flow.nd);
                            subgraph: `match` -> run_workflow (compose_flow.nd).
  2. Iterative refinement — leaf: bounded `while` (revise_loop.nd);
                            subgraph: `while` -> run_workflow (inline).
  3. The two real DIFFERENCES vs a flat graph (not gaps): within a SINGLE workflow
     there is no per-step guard (all declared siblings run) and no cyclic edge
     (a back-edge is rejected) — because skipping/iterating is done by composition,
     not by edges. See EVALUATION.md for the honest trade-offs.

Run:
    PYTHONPATH="C:/dev/Coding Language/src" "C:/dev/Coding Language/.venv/Scripts/python.exe" topology_demo.py
"""

import os
import sys

sys.path.insert(0, "C:/dev/Coding Language/src")  # dev source must win (CLAUDE.md)

from nodus.runtime.embedding import NodusRuntime  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")


# ---- node/handler implementations (host content; the graph is Nodus) ----------
def classify_text(text: str) -> str:
    t = text.lower()
    if any(w in t for w in ("refund", "charge", "invoice", "billing")):
        return "billing"
    if any(w in t for w in ("crash", "error", "bug", "update")):
        return "technical"
    return "general"


def grade(text: str) -> int:
    # Deterministic "quality": each revise pass adds one "revised" marker (+20).
    return min(100, 40 + 20 * text.count("revised"))


def _write(workdir: str, name: str, text: str) -> int:
    os.makedirs(workdir, exist_ok=True)
    with open(os.path.join(workdir, name), "w", encoding="utf-8") as fh:
        fh.write(text + "\n")
    return 1


def _runtime(report_name: str | None, ran_sink: list | None = None) -> NodusRuntime:
    rt = NodusRuntime(timeout_ms=None, max_steps=None, allowed_paths=[OUT])
    reg = rt.register_function
    reg("input_text", lambda: "The new update keeps crashing and support never replied.", arity=0)
    reg("topic", lambda: "electric cargo bikes", arity=0)
    reg("workdir", lambda: OUT, arity=0)
    reg("classify_text", classify_text, arity=1)
    reg("handle_billing", lambda t: "Refund issued; see billing FAQ.", arity=1)
    reg("handle_technical", lambda t: "Escalated to engineering; workaround attached.", arity=1)
    reg("handle_general", lambda t: "Thanks for reaching out; here's how to proceed.", arity=1)
    reg("generate", lambda topic: f"Draft: a short note on {topic}.", arity=1)
    reg("grade", grade, arity=1)
    reg("revise", lambda t: t + " revised", arity=1)
    if report_name is not None:
        reg("write_report", lambda wd, txt: _write(wd, report_name, txt), arity=2)
    # `note`/`ran` record which steps actually executed (used by the composition +
    # boundary probes). Harmless no-op if a flow doesn't call it.
    reg("note", lambda name: (ran_sink.append(name) if ran_sink is not None else None, 0)[1], arity=1)
    reg("ran", lambda name: (ran_sink.append(name) if ran_sink is not None else None, 0)[1], arity=1)
    return rt


def _run_file(name: str, report_name: str, ran_sink: list | None = None):
    rt = _runtime(report_name, ran_sink=ran_sink)
    res = rt.run_file(os.path.join(HERE, name))
    rt.shutdown()
    return res


def _run_src(src: str, ran_sink: list | None = None):
    rt = _runtime(None, ran_sink=ran_sink)
    res = rt.run_source(src)
    rt.shutdown()
    return res


# Iterative SUBGRAPH by composition: a `while` runs a sub-workflow each pass.
REVISE_SUBGRAPH = '''import "std:memory" as memory
workflow revise_pass {
    step revise { note("revise_pass.revise"); memory.put("text", memory.get("text") + " revised"); return "ok" }
    step regrade after revise { memory.put("score", grade(memory.get("text"))); return memory.get("score") }
}
workflow refine {
    step draft { memory.put("text", "draft"); memory.put("score", grade(memory.get("text"))); return memory.get("score") }
    step loop after draft {
        let n = 0i
        while (memory.get("score") < 80i && n < 5i) {
            run_workflow(revise_pass)
            n = n + 1i
        }
        return {"passes": n, "score": memory.get("score")}
    }
}
let r = run_workflow(refine)
print("iterative subgraph: \\(r["steps"]["loop"]) (each pass a real sub-DAG)")
'''

# Within ONE flat workflow, sibling steps all run — routing must be composition.
ALL_HANDLERS = '''import "std:memory" as memory
workflow all_handlers {
    step classify { memory.put("kind", classify_text(input_text())); return memory.get("kind") }
    step billing after classify { ran("billing"); return "b" }
    step technical after classify { ran("technical"); return "t" }
    step general after classify { ran("general"); return "g" }
}
let r = run_workflow(all_handlers)
print("in ONE flat workflow, all declared handler steps ran: \\(r["steps"])")
'''

# Within ONE workflow, a back-edge is not an edge — it is rejected.
CYCLE = '''workflow revise_cycle {
    step generate after revise { return "gen" }
    step revise after generate { return "rev" }
}
let r = run_workflow(revise_cycle)
print("\\(r)")
'''


def section(n: int, title: str) -> None:
    print(f"\n{'='*74}\n{n}. {title}\n{'='*74}", flush=True)


def main() -> int:
    section(1, "Conditional ROUTING  (LangGraph add_conditional_edges)")
    r = _run_file("route_flow.nd", "route_report.txt")
    sys.stdout.write(r.get("stdout", ""))
    print("  leaf routing: in-step `match` calls one handler function.")
    ran: list = []
    r = _run_file("compose_flow.nd", "compose_report.txt", ran_sink=ran)
    sys.stdout.write(r.get("stdout", ""))
    print(f"  subgraph routing: `match` -> run_workflow; only one pipeline ran: {ran}")
    print("  (LangGraph skips a node in a flat graph; Nodus never calls the other sub-DAG.)")

    section(2, "Iterative REFINEMENT  (LangGraph revise cycle)")
    r = _run_file("revise_loop.nd", "revise_report.txt")
    sys.stdout.write(r.get("stdout", ""))
    print("  leaf iteration: a bounded `while` inside one step.")
    ran = []
    r = _run_src(REVISE_SUBGRAPH, ran_sink=ran)
    sys.stdout.write(r.get("stdout", ""))
    print(f"  subgraph iteration: `while` -> run_workflow; sub-DAG ran per pass: {ran}")

    section(3, "The two real DIFFERENCES vs one flat graph (not capability gaps)")
    ran = []
    r = _run_src(ALL_HANDLERS, ran_sink=ran)
    sys.stdout.write(r.get("stdout", ""))
    print(f"  (a) no per-step guard: sibling steps all ran {ran} -> skip via COMPOSITION (section 1),")
    print("      not by pruning a node inside one workflow.")
    r = _run_src(CYCLE)
    print(f"  (b) no cyclic edge inside a workflow: {r.get('stdout', '').strip()}")
    print("      -> iterate via COMPOSITION / control flow (section 2), not a back-edge.")

    print(f"\n{'='*74}")
    print("Bottom line: LangGraph = one FLAT graph (routing/cycles are edges). Nodus =")
    print("HIERARCHICAL COMPOSITION (control flow picks which nested workflow runs). Both")
    print("express conditional and iterative topology; the trade-off is what you keep:")
    print("  - LangGraph: one graph to visualize and durably replay as a single unit.")
    print("  - Nodus: language-native control flow + modular sub-DAGs, but the orchestrating")
    print("    `match`/`while` lives in a step body, not as its own checkpointed node.")
    print("Full findings + code citations: EVALUATION.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
