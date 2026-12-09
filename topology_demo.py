"""
topology_demo.py — LangGraph's dynamic topology in Nodus: routing, loops, and
parallel branches that write the same state.

    python topology_demo.py

The main deliverable, `langgraph_flow.nd`, is the static graph. EVALUATION.md
discusses what each model keeps.
"""

import os
import sys

from nodus.runtime.embedding import NodusRuntime

import host

HERE = os.path.dirname(os.path.abspath(__file__))


def grade(text: str) -> int:
    # Deterministic "quality": each revise pass adds one "revised" marker (+20).
    return min(100, 40 + 20 * text.count("revised"))


def run(source: str, *, text: str = host.TEXT, ran: list | None = None, filename: str | None = None) -> str:
    """Run a flow and return what it printed. `ran` collects the steps that note themselves."""
    ran = [] if ran is None else ran
    rt = NodusRuntime(timeout_ms=None, max_steps=None, allowed_paths=[host.OUTPUT_DIR])
    reg = rt.register_function
    reg("input_text", lambda: text, arity=0)
    reg("topic", lambda: "electric cargo bikes", arity=0)
    reg("workdir", lambda: host.OUTPUT_DIR, arity=0)
    reg("classify_text", host.classify_text, arity=1)
    reg("handle_billing", lambda t: "Refund issued; see billing FAQ.", arity=1)
    reg("handle_technical", lambda t: "Escalated to engineering; workaround attached.", arity=1)
    reg("handle_general", lambda t: "Thanks for reaching out; here's how to proceed.", arity=1)
    reg("generate", lambda topic: f"Draft: a short note on {topic}.", arity=1)
    reg("grade", grade, arity=1)
    reg("revise", lambda t: t + " revised", arity=1)
    reg("write_report", host.write_report, arity=2)
    reg("note", ran.append, arity=1)
    result = rt.run_source(source, filename=filename)
    rt.shutdown()
    if not result["ok"]:
        raise RuntimeError(result["error"]["message"])
    return result["stdout"]


def run_file(name: str, **kwargs) -> str:
    path = os.path.join(HERE, name)
    with open(path, encoding="utf-8") as fh:
        return run(fh.read(), filename=path, **kwargs)


# A back-edge is not an edge: Nodus refuses the graph.
CYCLE = """workflow revise_cycle {
    step generate after revise { return "gen" }
    step revise after generate { return "rev" }
}
fn main() { print(run_workflow(revise_cycle).message) }
main()
"""


def section(title: str) -> None:
    print(f"\n{title}\n{'-' * len(title)}", flush=True)


def main() -> int:
    section("Conditional routing  (LangGraph: add_conditional_edges)")
    sys.stdout.write(run_file("route_flow.nd"))
    ran: list = []
    sys.stdout.write(run_file("compose_flow.nd", ran=ran))
    print(f"only one pipeline ran: {ran}")

    section("Revise until good enough  (LangGraph: a cycle)")
    sys.stdout.write(run_file("revise_loop.nd"))

    section("Parallel branches writing the same state  (LangGraph: a reducer)")
    sys.stdout.write(run_file("reducer_flow.nd"))

    section("Where the models differ: no cyclic edge")
    sys.stdout.write(run(CYCLE))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
