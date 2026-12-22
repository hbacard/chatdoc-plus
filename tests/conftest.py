import json
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))

from fake_llm import FakeLLM

from chatdoc_plus.api import create_app
from chatdoc_plus.settings import Settings

VOLCANO = "# Volcanoes\n\nMount Etna erupted in 1669 and destroyed several villages in Sicily."
BREAD = "# Bread\n\nSourdough needs a starter made of flour and water, fed every day."


@pytest.fixture
def llm() -> Iterator[FakeLLM]:
    server = FakeLLM()
    server.start()
    yield server
    server.stop()


@pytest.fixture
def settings(llm: FakeLLM, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.chdir(tmp_path)  # so that a developer's .env is not read
    return Settings(llm_base_url=llm.url, data_dir=tmp_path / "data", allowed_hosts=["testserver"])


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as client:
        yield client


class Notebook:
    """Shortcuts to use one notebook through the API."""

    def __init__(self, client: TestClient):
        self.client = client
        self.id: str = client.post("/api/notebooks").json()["id"]

    @property
    def url(self) -> str:
        return f"/api/notebooks/{self.id}"

    def get(self) -> dict[str, Any]:
        return self.client.get(self.url).json()

    def upload(self, name: str, data: bytes | str) -> Any:
        content = data.encode() if isinstance(data, str) else data
        return self.client.post(f"{self.url}/sources", files={"file": (name, content)})

    def wait(self) -> dict[str, Any]:
        """Wait until nothing is being indexed, summarized or written."""
        for _ in range(500):
            state = self.get()
            busy = any(
                s["status"] == "indexing" or (s["status"] == "ready" and s["summary"] is None)
                for s in state["sources"]
            ) or any(n["status"] == "writing" for n in state["notes"])
            if not busy:
                return state
            time.sleep(0.01)
        raise AssertionError(f"still busy: {state}")

    def ask(self, question: str, source_ids: list[str] | None = None) -> list[dict[str, Any]]:
        if source_ids is None:
            source_ids = [s["id"] for s in self.get()["sources"]]
        body = {"message": question, "source_ids": source_ids}
        response = self.client.post(f"{self.url}/chat", json=body)
        assert response.status_code == 200
        return [json.loads(line) for line in response.text.splitlines()]


@pytest.fixture
def notebook(client: TestClient) -> Notebook:
    return Notebook(client)


@pytest.fixture
def library(notebook: Notebook) -> Notebook:
    """A notebook with two indexed documents."""
    notebook.upload("etna.md", VOLCANO)
    notebook.upload("bread.md", BREAD)
    notebook.wait()
    return notebook
