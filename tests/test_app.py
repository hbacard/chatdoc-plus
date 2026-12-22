"""The whole app through its API, with a fake model server."""

import pytest
from conftest import BREAD, VOLCANO, Notebook
from fastapi.testclient import TestClient

from chatdoc_plus.api import create_app


def types(events):
    return [event["type"] for event in events if event["type"] != "text"]


# Sources


def test_upload_index_and_overview(library: Notebook):
    state = library.get()
    assert state["title"] == "etna"
    assert [s["status"] for s in state["sources"]] == ["ready", "ready"]
    assert state["sources"][0]["summary"] == "A short summary."
    assert len(state["sources"][0]["questions"]) == 3
    assert state["sources"][0]["color"] != state["sources"][1]["color"]


def test_same_document_twice_is_refused(library: Notebook):
    response = library.upload("copy.md", VOLCANO)
    assert (response.status_code, response.json()["code"]) == (409, "duplicate")


def test_a_title_chosen_by_the_user_is_kept(notebook: Notebook):
    notebook.client.patch(notebook.url, json={"title": "Mine"})
    notebook.upload("etna.md", VOLCANO)
    assert notebook.get()["title"] == "Mine"


def test_failed_indexing_can_be_retried(notebook: Notebook, llm):
    llm.embeddings_down = True
    source = notebook.upload("etna.md", VOLCANO).json()
    failed = notebook.wait()["sources"][0]
    assert (failed["status"], failed["error"]) == ("error", "model_missing")
    llm.embeddings_down = False
    notebook.client.post(f"/api/sources/{source['id']}/retry")
    assert notebook.wait()["sources"][0]["status"] == "ready"


def test_deleted_source_is_no_longer_found(library: Notebook):
    etna = library.get()["sources"][0]
    library.client.delete(f"/api/sources/{etna['id']}")
    events = library.ask("When did Mount Etna erupt?", [etna["id"]])
    assert events[-1]["message"]["citations"] == []
    assert "1669" not in events[-1]["message"]["content"]


def test_deleting_a_notebook_removes_everything(library: Notebook):
    source = library.get()["sources"][0]
    library.ask("When did Etna erupt?")
    assert library.client.delete(library.url).status_code == 204
    assert library.client.get(library.url).status_code == 404
    assert library.client.get(f"/api/sources/{source['id']}/pages").status_code == 404


def test_everything_survives_a_restart_and_a_new_embedding_model(settings, llm):
    with TestClient(create_app(settings)) as client:
        notebook = Notebook(client)
        notebook.upload("etna.md", VOLCANO)
        notebook.wait()
    llm.models.append("other-embed")
    changed = settings.model_copy(update={"embed_model": "other-embed"})
    with TestClient(create_app(changed)) as client:
        notebook.client = client
        notebook.wait()
        citations = notebook.ask("When did Mount Etna erupt?")[-1]["message"]["citations"]
    assert "1669" in citations[0]["text"]


# Chat


def test_answer_cites_the_right_passage(library: Notebook):
    events = library.ask("What does sourdough need?")
    assert types(events) == ["question", "search", "done"]
    message = events[-1]["message"]
    [citation] = message["citations"]
    assert citation["source_name"] == "bread.md"
    page = library.client.get(f"/api/sources/{citation['source_id']}/pages").json()[0]["text"]
    assert page[citation["start"] : citation["stop"]] == citation["text"]
    assert library.get()["messages"][-1] == message


def test_only_selected_sources_are_searched(library: Notebook, llm):
    etna = library.get()["sources"][0]["id"]
    library.ask("What does sourdough need?", [etna])
    assert "Sourdough" not in str(llm.requests[-1])


def test_model_can_search_again_and_read_pages(library: Notebook, llm):
    script = iter(
        [
            ("search", {"query": "sourdough starter"}),
            ("read_pages", {"document": 1, "first": 1, "last": 9}),
            "Etna [1], then bread [2], then the page [3].",
        ]
    )
    llm.reply = lambda body: next(script)
    events = library.ask("Compare the two documents please")
    assert types(events) == ["question", "search", "search", "read", "done"]
    assert events[-2]["type"] == "text"
    assert len(events[-1]["message"]["citations"]) >= 2


def test_reading_budget_is_enforced(library: Notebook, llm):
    llm.reply = lambda body: (
        "Done." if "No more reading" in str(body["messages"][-1]) else ("search", {"query": "etna"})
    )
    assert library.ask("When did Mount Etna erupt?")[-1]["message"]["content"] == "Done."


@pytest.mark.parametrize("declared", [True, False])
def test_models_without_tools_still_answer(library: Notebook, llm, declared):
    if declared:
        llm.capabilities = ["completion"]
    llm.reply = lambda body: 400 if body.get("tools") else "In 1669 [1]."
    for _ in range(2):
        events = library.ask("When did Mount Etna erupt?")
        assert events[-1]["message"]["content"] == "In 1669 [1]."
    assert sum(bool(r.get("tools")) for r in llm.requests) == (0 if declared else 1)


def test_history_is_sent_without_old_citations(library: Notebook, llm):
    library.ask("What does sourdough need?")
    library.ask("When did Mount Etna erupt?")
    earlier = llm.requests[-1]["messages"][1:-1]
    assert [m["role"] for m in earlier] == ["user", "assistant"]
    assert earlier[0]["content"] == "What does sourdough need?"
    assert "[1]" not in str(earlier[1]["content"])


def test_short_follow_up_is_searched_with_the_previous_question(library: Notebook):
    library.ask("What does sourdough need?")
    search = next(e for e in library.ask("Why?") if e["type"] == "search")
    assert "sourdough" in search["query"]


def test_chat_without_sources(notebook: Notebook):
    assert types(notebook.ask("Hi")) == ["question", "done"]


def test_unreachable_server_is_explained(library: Notebook, llm):
    llm.models.clear()
    assert library.ask("Hello there")[-1]["code"] == "no_model"
    llm.stop()
    for _ in range(100):
        code = library.ask("Hello there")[-1].get("code")
        if code == "llm_unreachable":
            break
    assert code == "llm_unreachable"


def test_clear_conversation(library: Notebook):
    library.ask("What does sourdough need?")
    library.client.delete(f"{library.url}/messages")
    assert library.get()["messages"] == []


# Notes


def write(notebook: Notebook, **changes):
    ids = [s["id"] for s in notebook.get()["sources"]]
    body = {"kind": "faq", "title": "FAQ", "source_ids": ids, "language": "fr", **changes}
    return notebook.client.post(f"{notebook.url}/notes", json=body)


def test_write_a_note(library: Notebook, llm):
    llm.reply = lambda body: "## FAQ\n\nEtna erupted in 1669 [1]."
    write(library)
    [note] = library.wait()["notes"]
    assert (note["status"], note["coverage"], len(note["citations"])) == ("ready", 1, 1)
    assert "Write it in French" in llm.requests[-1]["messages"][-1]["content"]


def test_long_documents_are_read_in_sections(library: Notebook, llm):
    llm.context = 4096
    text = "\n\n".join(f"Fact {i}: " + "detail " * 100 for i in range(300))
    library.upload("long.txt", text)
    library.wait()
    llm.requests.clear()
    llm.reply = lambda body: "- a fact [1]"
    write(library)
    [note] = library.wait()["notes"]
    assert note["status"] == "ready"
    assert 0 < note["coverage"] < 1
    assert len(llm.requests) == 13  # 12 sections, then the note
    assert max(len(str(r["messages"])) for r in llm.requests) < 4096 * 3


def test_note_needs_a_source(notebook: Notebook):
    assert write(notebook).json()["code"] == "no_sources"


def test_save_an_answer_as_a_note(library: Notebook):
    message = library.ask("What does sourdough need?")[-1]["message"]
    body = {"title": "Bread", "message_id": message["id"]}
    note = library.client.post(f"{library.url}/notes/saved", json=body).json()
    assert (note["content"], note["citations"]) == (message["content"], message["citations"])


# Setup and security


def test_status(client: TestClient, llm):
    status = client.get("/api/status").json()
    assert (status["chat_model"], status["chat_models"]) == ("tiny-chat", ["tiny-chat"])
    assert status["problems"] == []
    llm.models, llm.context = ["tiny-chat"], 4096
    codes = [p["code"] for p in client.get("/api/status").json()["problems"]]
    assert codes == ["embed_model_missing", "small_context"]


def test_chat_model_can_be_changed(client: TestClient, llm):
    llm.models.append("big-chat")
    client.put("/api/preferences", json={"chat_model": "big-chat"})
    assert client.get("/api/status").json()["chat_model"] == "big-chat"


def test_other_websites_are_kept_out(client: TestClient):
    evil = {"origin": "http://evil.example"}
    assert client.post("/api/notebooks", headers=evil).status_code == 403
    assert client.get("/api/notebooks", headers={"host": "evil.example"}).status_code == 403
    assert client.post("/api/notebooks", headers={"origin": "http://testserver"}).status_code == 201


def test_size_limit(settings):
    app = create_app(settings.model_copy(update={"max_upload_mb": 0}))
    with TestClient(app) as client:
        assert Notebook(client).upload("bread.md", BREAD).status_code == 413
