<h1 align="center">ChatDoc+</h1>

<p align="center">
Ask your documents, on your own machine. Every answer shows where it comes from.
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshot-dark.png">
    <img src="docs/screenshot.png" alt="A question about three documents. The answer has colored citations, and the cited passage is highlighted in the document on the right.">
  </picture>
</p>

> [!WARNING]
> **Version 2 is a complete rewrite and breaks everything from version 1.** The code, the
> dependencies, the commands and the way models are installed have all changed. If you forked this
> repository or built on it, read [MIGRATION.md](MIGRATION.md) before you pull. Version 1 stays
> available, without support, on the [`v1`](https://github.com/hbacard/chatdoc-plus/tree/v1) branch.

- **Notebooks.** Group PDF, Word, PowerPoint, Markdown, HTML, CSV and text files, and choose which ones to ask.
- **Citations you can check.** Each source has a highlighter color. Click a citation to see the exact passage.
- **Notes in one click.** A briefing, a study guide, an FAQ or a timeline, written from your sources.
- **Your models.** Ollama by default, or any OpenAI-compatible server: vLLM, LiteLLM, LM Studio and others.
- **Your data.** Documents, conversations and the search index stay in one folder on your disk. No account, no telemetry.

The interface is in English and French. Answers follow the language of your question.

## Quick start

You need [Ollama](https://ollama.com) and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
ollama pull qwen3.5:9b    # answers your questions
ollama pull bge-m3        # searches your documents, in many languages

uv tool install git+https://github.com/hbacard/chatdoc-plus
chatdoc-plus
```

Your browser opens on <http://localhost:8501>. Drop a document and ask.

Any chat model works. One that supports tools gives better answers, because it can search several
times. If your machine is short on memory, take a smaller one and pick it at the top right of the app.

> [!TIP]
> **Give the model room to read.** With less than 24 GB of video memory, Ollama limits models to
> 4,096 tokens, about 6 pages. In Ollama's settings, raise "Context length" to 16k or more, or start it with
> `OLLAMA_CONTEXT_LENGTH=16384 ollama serve`. ChatDoc+ adapts to the size it finds.

If something doesn't work, `chatdoc-plus doctor` tests each part and tells you what to fix.

## Other model servers

Settings are environment variables, or lines in a `.env` file in the folder where you start the
app. [`.env.example`](.env.example) lists them all.

**vLLM** serves one model per process, so chat and embeddings have two addresses:

```bash
vllm serve Qwen/Qwen3-8B --port 8000 --enable-auto-tool-choice --tool-call-parser hermes
vllm serve BAAI/bge-m3 --port 8001
```

```ini
CHATDOC_LLM_BASE_URL=http://localhost:8000/v1
CHATDOC_EMBED_BASE_URL=http://localhost:8001/v1
CHATDOC_EMBED_MODEL=BAAI/bge-m3
```

**A LiteLLM proxy, or a hosted API:**

```ini
CHATDOC_LLM_BASE_URL=http://localhost:4000/v1
CHATDOC_LLM_API_KEY=sk-...
CHATDOC_LLM_MODEL=my-chat-model
CHATDOC_EMBED_MODEL=my-embedding-model
```

With a hosted API, the passages used to answer leave your machine, and so does the full text of
each document when it is indexed there.

**Docker**, with a Qdrant server and Ollama on the host: `docker compose up`.

## How it works

```mermaid
flowchart LR
    D[Documents] --> P[Pages] --> C[Passages] --> Q[(Qdrant)]
    U[Question] --> S[Hybrid search] --> A[Pydantic AI agent] --> R[Answer with citations]
    Q --> S
    A -- searches again, reads pages --> S
```

1. **Reading.** Each file becomes pages of text, then passages of about 1,100 characters. A passage never crosses a page, which is what makes citations exact.
2. **Indexing.** Each passage gets a vector for its meaning and a BM25 vector for its words, in one Qdrant collection. Qdrant runs inside the app, or as a server if you set `CHATDOC_QDRANT_URL`.
3. **Searching.** Both rankings are merged. Meaning finds paraphrases, words find names and numbers.
4. **Answering.** Every question starts with one search, so that small models also answer from the documents. The [Pydantic AI](https://pydantic.dev/docs/ai/) agent can then search again or read whole pages, within a budget set by the model's context window. A model without tool support answers from the first search.
5. **Citing.** The model only sees numbered passages. A number that matches no passage is removed.

There is no LangChain and no LlamaIndex: the pipeline is a few short files in
[`src/chatdoc_plus`](src/chatdoc_plus), meant to be read and changed.

### Limits

- A citation shows where the model says it looked. It doesn't prove that the sentence is right: click and check.
- Scanned PDFs have no text to read. Run them through OCR first, with [OCRmyPDF](https://ocrmypdf.readthedocs.io) for example.
- Images, charts and complex tables are not understood.
- Notes on very long sources are written from an evenly spread selection of the text. The note tells you how much was read.

## Security

ChatDoc+ has no login. It only listens to your own machine, and refuses requests that come from
other websites. To share it on a network, put a reverse proxy with authentication in front of it,
keep the original `Host` header, and add your domain to `CHATDOC_ALLOWED_HOSTS`. Everyone who gets
in shares the same notebooks.

A document can contain text written to manipulate the model. The model can only search and read the
notebook's own sources, and the interface never loads images or scripts from an answer.

Your data is in `~/.chatdoc-plus`. To back it up or move it, stop the app and copy the folder. To
erase everything, delete it.

## Contributing

Issues and pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) explains the setup.

## License

[MIT](LICENCE)
