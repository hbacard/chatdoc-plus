# From version 1 to version 2

Version 2 shares its name and its purpose with version 1, and nothing else. No code was kept, so
there is no gradual upgrade path. If you use the app, the switch takes a few minutes. If you
imported its code or keep a fork, expect every import to break.

## I use the app

1. Follow the [quick start](README.md#quick-start). It doesn't touch your version 1 folder.
2. Add your documents again. Version 1 didn't store anything, so there is nothing to transfer.
3. Once you are happy with version 2, delete the old folder and its `.venv`. The model in
   `models/` takes about 5 GB.

To keep the same model, import the file you already have into Ollama:

```bash
cd chatdoc-plus/models
echo "FROM ./neuralbeagle14-7b.Q5_K_M.gguf" > Modelfile
ollama create neuralbeagle14 -f Modelfile
```

It is from early 2024. A recent model of the same size will answer better.

## I have a fork, or code that depends on version 1

**Your fork doesn't change until you sync it.** If you do, `app.py` will conflict with its
deletion. To stay on version 1, follow the `v1` branch instead of `main`:

```bash
git remote add upstream https://github.com/hbacard/chatdoc-plus.git   # if you don't have it yet
git fetch upstream
git switch -c my-v1 upstream/v1
```

Version 1 gets no fixes, security fixes included. Its dependencies are pinned to January 2024
versions, so review them if you expose it to anyone.

To move your changes to version 2, start from a new branch and find the new place for each one:

| Version 1 | Version 2 |
|---|---|
| `streamlit run app.py` | `chatdoc-plus` |
| `python3 download_model.py` | `ollama pull <model>` |
| `requirements.txt` | `pyproject.toml` and `uv.lock` |
| llama-cpp-python, a GGUF file in `models/` | any OpenAI-compatible server, see `llm.py` |
| `set_llm(n_ctx, temperature, ...)` | server settings, and `CHATDOC_*` variables in `settings.py` |
| `GPTVectorStoreIndex` from LlamaIndex | `chunking.py`, `sparse.py` and `index.py`, on Qdrant |
| `SimpleDirectoryReader` | `parsing.py` |
| `get_document_based_response()` | `Chat.answer()` in `chat.py` |
| `get_qa_system_answer()` | the same, with no source selected |
| `system_prompt_en`, `system_prompt_fr` | `GROUNDED` and `FREE` in `chat.py` |
| "Response Language" menu | answers follow the language of the question |
| Streamlit interface | React, in `frontend/` |

Some file types that LlamaIndex could read are not supported yet: EPUB, notebooks, mailboxes,
images and audio. Adding one is a function in `parsing.py`.

Python 3.10 is no longer supported. Version 2 needs 3.11 or later.

## Is the version 2 API stable?

The command line, the `CHATDOC_*` variables and the data folder follow semantic versioning: a
breaking change means version 3. The Python modules and the HTTP API under `/api` are internal and
can change in any release. If you build on them, pin an exact version.
