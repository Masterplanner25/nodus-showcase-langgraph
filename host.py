"""
host.py — embedding harness for langgraph_flow.nd.

The "node" work is deterministic (no LLM needed) so the graph runs with no key.
Nodus owns the graph/control-flow; the host supplies the node implementations —
the same split LangGraph draws between the graph runner and the node callables.

Run:
    PYTHONPATH="C:/dev/Coding Language/src" "C:/dev/Coding Language/.venv/Scripts/python.exe" host.py

Env knobs:
    LG_TEXT = the input text to analyze
"""

import os
import sys

sys.path.insert(0, "C:/dev/Coding Language/src")  # dev source must win (CLAUDE.md)

from nodus.runtime.embedding import NodusRuntime  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(HERE, "output")
TEXT = os.environ.get("LG_TEXT", "The new update keeps crashing and support never replied.")

NEG = {"crash", "crashing", "never", "broken", "fail", "bug", "angry"}


def classify_text(text: str) -> str:
    t = text.lower()
    if any(w in t for w in ("refund", "charge", "invoice", "billing")):
        return "billing"
    if any(w in t for w in ("crash", "error", "bug", "update")):
        return "technical"
    return "general"


def score_sentiment(text: str) -> str:
    return "negative" if any(w in text.lower() for w in NEG) else "positive"


def extract_keywords(text: str):
    stop = {"the", "and", "a", "to", "of", "keeps", "never"}
    words = [w.strip(".,!?").lower() for w in text.split()]
    seen, out = set(), []
    for w in words:
        if len(w) > 3 and w not in stop and w not in seen:
            seen.add(w)
            out.append(w)
    return out[:4]


def write_report(workdir: str, report: str) -> int:
    os.makedirs(workdir, exist_ok=True)
    with open(os.path.join(workdir, "report.txt"), "w", encoding="utf-8") as fh:
        fh.write(report + "\n")
    return 1


def main() -> int:
    import llm_provider
    chat, label = (None, None) if os.environ.get("LG_MOCK") == "1" else llm_provider.get_chat()
    print(f"[mode] {'REAL ' + label if chat else 'DETERMINISTIC (no API key)'}")

    # In REAL mode the classify/sentiment NODES are LLM-backed (one-word answers);
    # deterministic otherwise. extract_keywords stays deterministic either way.
    classify_node = classify_text
    sentiment_node = score_sentiment
    if chat:
        def classify_node(text):  # noqa: F811
            out = chat("Classify the ticket as exactly one word: billing, technical, or general.", text)
            w = out.strip().lower().split()[0] if out.strip() else "general"
            return w if w in ("billing", "technical", "general") else "general"

        def sentiment_node(text):  # noqa: F811
            out = chat("Reply with exactly one word: positive or negative.", text)
            return "negative" if "negative" in out.lower() else "positive"

    rt = NodusRuntime(timeout_ms=None, max_steps=None, allowed_paths=[OUTPUT_DIR])
    rt.register_function("input_text", lambda: TEXT, arity=0)
    rt.register_function("workdir", lambda: OUTPUT_DIR, arity=0)
    rt.register_function("classify_text", classify_node, arity=1)
    rt.register_function("score_sentiment", sentiment_node, arity=1)
    rt.register_function("extract_keywords", extract_keywords, arity=1)
    rt.register_function("write_report", write_report, arity=2)

    result = rt.run_file(os.path.join(HERE, "langgraph_flow.nd"))
    rt.shutdown()

    sys.stdout.write(result.get("stdout", ""))
    if result.get("stderr"):
        sys.stderr.write(result["stderr"])
    if not result.get("ok", False):
        print("FLOW ERROR:", result.get("error"), file=sys.stderr)
        return 1
    print(f"\nOK. Report in: {OUTPUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
