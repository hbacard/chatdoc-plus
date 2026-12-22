# Changelog

This project follows [semantic versioning](https://semver.org).

## 2.0.0

**A complete rewrite. Nothing from version 1 is compatible.** See [MIGRATION.md](MIGRATION.md).

### Added

- Notebooks that keep their sources, conversation and notes between sessions.
- Several documents at once, with a choice of which ones to ask.
- Citations that open the exact passage in the document.
- An agent that can search several times and read whole pages before it answers.
- Follow-up questions, answers shown as they are written, and a stop button.
- A summary and suggested questions for each new document.
- One-click notes: briefing, study guide, FAQ, timeline. Export to Markdown.
- Any OpenAI-compatible model server, and a model menu in the app.
- `chatdoc-plus doctor`, which tests the setup and says what to fix.
- Interface in English and French, light and dark, usable on a phone.
- Tests, continuous integration and a Docker setup.

### Changed

- Models run in Ollama or another server instead of llama-cpp-python inside the app.
- Documents are indexed once, in Qdrant, instead of at every question.
- The retrieval pipeline is written for this project and replaces LlamaIndex and LangChain.
- A React interface served by FastAPI replaces Streamlit.
- Python 3.11 or later is required.

### Removed

- `app.py`, `download_model.py`, `requirements.txt` and the `models/` folder.
- Reading of file types that only LlamaIndex handled, such as EPUB, images and audio.

## 1.0.0

The original version, from January 2024: a Streamlit app with Llama-Index, LangChain and
llama-cpp-python. It is kept on the `v1` branch, without support.
