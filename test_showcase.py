"""The README's claims, checked by running the demos. Needs no API key."""

import os
import pathlib
import shutil
import subprocess
import sys

import pytest

import host
import topology_demo

HERE = pathlib.Path(__file__).resolve().parent
KEYS = ("LG_MOCK", "LG_TEXT", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LLM_BASE_URL")


def start(tmp_path, script, **env):
    """Run a script from a copy, so what it writes is this run's and not a leftover."""
    for src in [*HERE.glob("*.py"), *HERE.glob("*.nd")]:
        shutil.copy(src, tmp_path)
    clean = {k: v for k, v in os.environ.items() if k not in KEYS}
    return subprocess.run(
        [sys.executable, script], cwd=tmp_path, timeout=120, capture_output=True,
        text=True, encoding="utf-8", env={**clean, "PYTHONIOENCODING": "utf-8", **env},
    )


def test_the_graph_prints_what_the_readme_shows(tmp_path):
    proc = start(tmp_path, "host.py")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    for line in (
        "[mode] DETERMINISTIC (no API key)",
        "graph ran; fan-in at 'merge' waited for both branches",
        'nodes -> {"classify": "technical", "sentiment": "negative", "keywords": [',
        '"respond": "high"}',
    ):
        assert line in proc.stdout
    report = (tmp_path / "output" / "report.txt").read_text(encoding="utf-8")
    assert report == ('[high] kind=technical, sentiment=negative, '
                      'keywords=["update", "crashing", "support", "replied"]\n')


def test_the_topology_demo_prints_what_the_readme_shows(tmp_path):
    proc = start(tmp_path, "topology_demo.py")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    for line in (
        "only one pipeline ran: ['tech.reproduce', 'tech.escalate']",
        "good enough after 3 pass(es); score 80",
        "both branches landed: 2 notes, score 3",
        "Dependency cycle detected: generate -> revise -> generate",
    ):
        assert line in proc.stdout


@pytest.fixture
def in_tmp(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)     # keeps .nodus/ and output/ out of the checkout
    monkeypatch.setattr(host, "OUTPUT_DIR", str(tmp_path / "output"))


@pytest.mark.parametrize("text, kind, reply", [
    ("I want a refund", "billing", "Refund issued"),
    ("It keeps crashing", "technical", "Escalated to engineering"),
    ("Hello there", "general", "Thanks for reaching out"),
])
def test_only_the_routed_handler_runs(in_tmp, text, kind, reply):
    out = topology_demo.run_file("route_flow.nd", text=text)
    for handler in ("billing", "technical", "general"):
        status = "completed" if handler == kind else "skipped"
        assert f'"{handler}": "{status}"' in out
    assert f"reply: {reply}" in out


def test_a_loop_that_never_gets_there_is_an_error(in_tmp, monkeypatch):
    monkeypatch.setattr(topology_demo, "grade", lambda text: 0)
    with pytest.raises(RuntimeError, match="exhausted its budget"):
        topology_demo.run_file("revise_loop.nd")


@pytest.mark.parametrize("old, new, error", [
    ("notes += [\"market", "notes = [\"market", "notes"),                # a plain write
    ("brief after market, rivals", "brief after market", "partial fold"),  # an unjoined read
])
def test_a_misused_reducer_is_refused_before_anything_runs(in_tmp, old, new, error):
    source = (HERE / "reducer_flow.nd").read_text(encoding="utf-8")
    assert source.count(old) == 1
    with pytest.raises(RuntimeError, match=error):
        topology_demo.run(source.replace(old, new))


def test_a_failing_node_fails_the_run(tmp_path):
    # It printed the failed step, then "OK", and exited 0.
    (tmp_path / "broken.py").write_text(
        "import host\n"
        "def boom(text):\n"
        "    raise RuntimeError('model is down')\n"
        "host.score_sentiment = boom\n"
        "raise SystemExit(host.main())\n"
    )
    proc = start(tmp_path, "broken.py")
    assert proc.returncode == 1
    assert "FLOW ERROR: step sentiment failed: model is down" in proc.stderr
    assert "OK. Report" not in proc.stdout


def test_a_key_without_nodus_llm_means_the_deterministic_nodes(tmp_path):
    (tmp_path / "nodus_llm.py").write_text("raise ImportError('nodus_llm')")
    proc = start(tmp_path, "host.py", ANTHROPIC_API_KEY="x")
    assert proc.returncode == 0, proc.stderr
    assert "[mode] DETERMINISTIC (no API key)" in proc.stdout
    assert "using mock" in proc.stderr


@pytest.mark.parametrize("src", sorted(p for p in HERE.glob("*.py") if not p.name.startswith("test_")),
                         ids=lambda p: p.name)
def test_imports_do_not_depend_on_one_machine(src):
    # The demo once put C:/dev checkouts on sys.path, so it ran on one machine only.
    assert "sys.path" not in src.read_text(encoding="utf-8")
