import type { ChatEvent, Note, NoteKind, Notebook, NotebookSummary, Source, Status } from "./types";

export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
  ) {
    super(message);
  }
}

async function send(method: string, path: string, body?: unknown, signal?: AbortSignal) {
  const isForm = body instanceof FormData;
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      signal,
      headers: body && !isForm ? { "Content-Type": "application/json" } : undefined,
      body: isForm ? body : body ? JSON.stringify(body) : undefined,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError("app_stopped", "ChatDoc+ is not running");
  }
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    throw new ApiError(problem.code ?? "internal", problem.message ?? response.statusText);
  }
  return response;
}

async function json<T>(method: string, path: string, body?: unknown): Promise<T> {
  return (await send(method, path, body)).json();
}

export const api = {
  status: () => json<Status>("GET", "/status"),
  setModel: (chat_model: string) => send("PUT", "/preferences", { chat_model }),

  notebooks: () => json<NotebookSummary[]>("GET", "/notebooks"),
  createNotebook: () => json<{ id: string }>("POST", "/notebooks"),
  notebook: (id: string) => json<Notebook>("GET", `/notebooks/${id}`),
  renameNotebook: (id: string, title: string) => send("PATCH", `/notebooks/${id}`, { title }),
  deleteNotebook: (id: string) => send("DELETE", `/notebooks/${id}`),

  upload: (notebook: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return json<Source>("POST", `/notebooks/${notebook}/sources`, form);
  },
  addText: (notebook: string, title: string, text: string) =>
    json<Source>("POST", `/notebooks/${notebook}/sources/text`, { title, text }),
  pages: (source: string) =>
    json<{ number: number; text: string }[]>("GET", `/sources/${source}/pages`),
  retrySource: (id: string) => send("POST", `/sources/${id}/retry`),
  deleteSource: (id: string) => send("DELETE", `/sources/${id}`),

  clearMessages: (notebook: string) => send("DELETE", `/notebooks/${notebook}/messages`),
  writeNote: (
    notebook: string,
    note: { kind: NoteKind; title: string; source_ids: string[]; language: string },
  ) => json<Note>("POST", `/notebooks/${notebook}/notes`, note),
  saveAnswer: (notebook: string, title: string, message_id: string) =>
    json<Note>("POST", `/notebooks/${notebook}/notes/saved`, { title, message_id }),
  deleteNote: (id: string) => send("DELETE", `/notes/${id}`),

  /** Ask a question. The answer arrives as one JSON event per line. */
  async *chat(
    notebook: string,
    message: string,
    source_ids: string[],
    signal: AbortSignal,
  ): AsyncGenerator<ChatEvent> {
    const body = { message, source_ids };
    const response = await send("POST", `/notebooks/${notebook}/chat`, body, signal);
    const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) return;
      buffer += value;
      const lines = buffer.split("\n");
      buffer = lines.pop()!;
      for (const line of lines) yield JSON.parse(line);
    }
  },
};
