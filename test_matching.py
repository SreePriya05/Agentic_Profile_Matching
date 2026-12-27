import pytest
from langgraph.checkpoint.sqlite import SqliteSaver
from streamlit.testing.v1 import AppTest

from matching_agent import build_agent, turn
from resume_tools import Index


@pytest.fixture(scope="module")
def index():
    return Index()


@pytest.fixture
def ask(index):
    g = build_agent(index)
    return lambda q: turn(g, "test", q)[0]


SEARCH = "Find me candidates with React and 3+ years experience"


def test_search(ask, index):
    s = ask(SEARCH)
    assert len(s["evidence"]) == 100 and len(s["shortlist"]) == 10
    assert all(
        x["years"] >= 3 and "React" in index.people[x["id"]]["skills"]
        for x in s["ranked"]
    )
    assert ".md L" in s["report"]


def test_compare(ask):
    ask(SEARCH)
    assert ask("Compare the top 3 matches side by side")["report"].count(" · ") >= 3


def test_explain(ask):
    ask(SEARCH)
    assert "tie" in ask("Why did John rank higher than Jane?")["report"]


def test_refine(ask, index):
    ask(SEARCH)
    s = ask("Make TypeScript mandatory and give preference to AWS experience")
    assert s["requirements"] == {
        "must": ["React", "TypeScript"],
        "preferred": ["AWS"],
        "years": 3,
        "role": None,
    }
    assert "C001 removed" in s["report"]
    assert all("TypeScript" in index.people[x["id"]]["skills"] for x in s["ranked"])


def test_relax(ask):
    before = ask(SEARCH)
    after = ask("Reduce minimum to 1 year")
    assert len(after["ranked"]) > len(before["ranked"])
    assert after["requirements"]["must"] == ["React"]


def test_rounds(ask):
    ask(SEARCH)
    assert len(ask("Deep screening")["analysis"]) == 10
    s = ask("Final recommendation")
    assert s["screening_round"] == 3 and s["report"].count("Human review") == 10


def test_questions(ask):
    ask(SEARCH)
    assert "Jane Smith" in ask("Generate interview questions for candidate 2")["report"]


def test_none(ask):
    assert "No matches" in ask("Find Rust developers with 10 years")["report"]


@pytest.fixture
def checkpoint_dir():
    from pathlib import Path
    from tempfile import TemporaryDirectory

    with TemporaryDirectory(dir="storage") as folder:
        yield Path(folder)


def test_checkpoint(index, checkpoint_dir):
    path = str(checkpoint_dir / "state.db")
    with SqliteSaver.from_conn_string(path) as saver:
        turn(build_agent(index, saver), "one", SEARCH)
    with SqliteSaver.from_conn_string(path) as saver:
        graph = build_agent(index, saver)
        assert len(turn(graph, "one", "Compare top 3")[0]["messages"]) == 4
        assert "Start with" in turn(graph, "two", "Compare top 3")[0]["report"]
        turn(graph, "one", "finish")
        assert not graph.get_state({"configurable": {"thread_id": "one"}}).next


def test_app():
    app = AppTest.from_file("app.py", default_timeout=60).run()
    assert not app.exception
    app.chat_input[0].set_value(SEARCH).run()
    assert not app.exception and len(app.chat_message) == 2
    app.chat_input[0].set_value("Compare top 3").run()
    assert not app.exception and len(app.chat_message) == 4


def test_hosted_and_fallback(index):
    from unittest.mock import Mock

    from cohere_tools import Request

    hosted = Mock()
    hosted.interpret.side_effect = [
        Request(intent="new", must=["React"], years=3, role="Frontend Developer"),
        Request(intent="explain"),
        Request(intent="questions"),
        ValueError("invalid response"),
    ]
    hosted.explain.return_value = "Both candidates received full experience points."
    hosted.questions.return_value = "How did you test the storefront?"
    g = build_agent(index, language=hosted)
    state, _ = turn(g, "hosted", SEARCH)
    assert state["backend"] == "Cohere" and len(state["ranked"]) == 34
    assert (
        hosted.explain.return_value
        in turn(g, "hosted", "Why John over Jane?")[0]["report"]
    )
    assert (
        hosted.questions.return_value
        in turn(g, "hosted", "Questions for candidate 2")[0]["report"]
    )
    state, _ = turn(g, "hosted", "Make TypeScript mandatory")
    assert state["backend"] == "Offline fallback"
    assert state["requirements"]["must"] == ["React", "TypeScript"]


def test_language_selector(monkeypatch):
    from cohere_tools import Cohere, Request

    monkeypatch.setenv("COHERE_API_KEY", "test-only")
    monkeypatch.setattr(
        Cohere, "interpret", lambda *_: Request(intent="new", must=["React"], years=3)
    )
    from streamlit import cache_resource

    cache_resource.clear()
    app = AppTest.from_file("app.py", default_timeout=60).run()
    assert app.selectbox[0].value == "Offline"
    app.selectbox[0].select("Cohere").run()
    app.chat_input[0].set_value(SEARCH).run()
    assert not app.exception and any(
        "Last response: Cohere" in x.value for x in app.caption
    )
    app.selectbox[0].select("Offline").run()
    app.chat_input[0].set_value("Compare top 3").run()
    assert not app.exception and len(app.chat_message) == 4
