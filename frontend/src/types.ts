export type Problem = { code: string; detail: string };

export type Status = {
  version: string;
  is_ollama: boolean;
  chat_model: string | null;
  chat_models: string[];
  embed_model: string;
  file_types: string[];
  max_upload_mb: number;
  problems: Problem[];
};

export type NotebookSummary = {
  id: string;
  title: string;
  updated_at: string;
  source_count: number;
};

export type Unit = "page" | "slide" | "part";

export type Source = {
  id: string;
  name: string;
  unit: Unit;
  color: number;
  status: "indexing" | "ready" | "error";
  progress: number;
  error: string | null;
  summary: string | null; // null until written, "" if that failed
  questions: string[];
  page_count: number;
};

export type Citation = {
  n: number;
  source_id: string;
  source_name: string;
  unit: Unit;
  color: number;
  page: number;
  start: number;
  stop: number;
  text: string;
};

export type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
};

export type NoteKind = "briefing" | "study_guide" | "faq" | "timeline";

export type Note = {
  id: string;
  kind: NoteKind | "answer";
  title: string;
  content: string;
  citations: Citation[];
  coverage: number;
  status: "writing" | "ready" | "error";
  progress: number;
  error: string | null;
};

export type Notebook = {
  id: string;
  title: string;
  sources: Source[];
  messages: Message[];
  notes: Note[];
};

export type ChatEvent =
  | { type: "question"; message: Message }
  | { type: "search"; query: string }
  | { type: "read"; source: string; first: number; last: number }
  | { type: "thinking" }
  | { type: "text"; text: string }
  | { type: "done"; message: Message }
  | { type: "error"; code: string; message: string };
