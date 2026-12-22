import { ArrowLeft, Eraser } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import { errorText, type Language, useLanguage, useText } from "../i18n";
import type { Citation, Message, Notebook, NoteKind, Source, Status } from "../types";
import { Chat, type Live } from "./Chat";
import { DropZone, useFileDrop } from "./DropZone";
import { Notes, NoteView } from "./Notes";
import { Reader } from "./Reader";
import { Setup } from "./Setup";
import { Sources, type Upload } from "./Sources";
import { Button, Confirm, type Confirmation, IconButton, Preferences } from "./ui";

/** What the right side shows. The reader remembers the note it was opened from. */
type Side =
  | { show: "notes" }
  | { show: "note"; id: string }
  | { show: "reader"; source: Source | Citation; from: Side };

type Tab = "sources" | "chat" | "notes"; // on small screens, one at a time

const isBusy = (notebook: Notebook) =>
  notebook.notes.some((n) => n.status === "writing") ||
  notebook.sources.some(
    (s) => s.status === "indexing" || (s.status === "ready" && s.summary === null),
  );

export function NotebookView(props: {
  id: string;
  initialFiles: File[];
  status: Status | null;
  refreshStatus: () => void;
  setLanguage: (language: Language) => void;
  onHome: () => void;
}) {
  const { id } = props;
  const t = useText();
  const language = useLanguage();
  const [notebook, setNotebook] = useState<Notebook | null>(null);
  const [loadError, setLoadError] = useState<unknown>(null);
  const [uploads, setUploads] = useState<Upload[]>([]);
  const [excluded, setExcluded] = useState<Set<string>>(new Set());
  const [side, setSide] = useState<Side>({ show: "notes" });
  const [tab, setTab] = useState<Tab>("chat");
  const [confirm, setConfirm] = useState<Confirmation | null>(null);
  const [live, setLive] = useState<Live | null>(null);
  const [error, setError] = useState<unknown>(null);
  const abort = useRef<AbortController | null>(null);

  const refresh = useCallback(async () => {
    const latest = await api.notebook(id);
    // While an answer is being written, the conversation on screen is ahead of the saved one.
    setNotebook((old) => (old && abort.current ? { ...latest, messages: old.messages } : latest));
  }, [id]);

  const attempt = (action: Promise<unknown>) => action.then(refresh).catch(setError);

  const upload = useCallback(
    async (files: File[]) => {
      const items = files.map((file) => ({ key: crypto.randomUUID(), name: file.name, file }));
      setUploads((old) => [...old, ...items]);
      setTab((old) => (old === "notes" ? "sources" : old));
      for (const { key, file } of items) {
        try {
          await api.upload(id, file);
          await refresh();
          setUploads((old) => old.filter((u) => u.key !== key));
        } catch (problem) {
          setUploads((old) => old.map((u) => (u.key === key ? { ...u, error: problem } : u)));
        }
      }
    },
    [id, refresh],
  );

  const started = useRef(false);
  useEffect(() => {
    if (started.current) return; // React runs effects twice in development
    started.current = true;
    refresh().catch(setLoadError);
    if (props.initialFiles.length) upload(props.initialFiles);
  }, [refresh, upload, props.initialFiles]);

  useEffect(() => () => abort.current?.abort(), []);

  const busy = notebook !== null && isBusy(notebook);
  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(() => refresh().catch(() => {}), 1200);
    return () => clearInterval(timer);
  }, [busy, refresh]);

  const over = useFileDrop(upload);
  const title = notebook?.title || t.untitled;

  if (loadError !== null) {
    return (
      <div className="mx-auto max-w-md space-y-4 px-4 pt-[20vh]">
        <p>{errorText(t, loadError)}</p>
        <Button onClick={props.onHome}>{t.back_home}</Button>
      </div>
    );
  }
  if (!notebook) return null;

  const selected = notebook.sources.filter((s) => s.status === "ready" && !excluded.has(s.id));
  const selectedIds = selected.map((s) => s.id);

  const add = (message: Message) =>
    setNotebook((old) => old && { ...old, messages: [...old.messages, message] });

  const ask = async (question: string) => {
    const controller = new AbortController();
    abort.current = controller;
    setError(null);
    setLive({ steps: [], text: "", thinking: false });
    const step = (text: string) =>
      setLive((old) => old && { ...old, steps: [...old.steps, text], text: "", thinking: false });
    let written = "";
    let asked = false;
    try {
      for await (const event of api.chat(id, question, selectedIds, controller.signal)) {
        switch (event.type) {
          case "question":
            asked = true;
            add(event.message);
            break;
          case "search":
            step(t.searching(event.query.split("\n").at(-1)!));
            break;
          case "read":
            step(t.reading(event.source, event.first, event.last));
            break;
          case "thinking":
            setLive((old) => old && { ...old, thinking: true });
            break;
          case "text":
            written += event.text;
            setLive((old) => old && { ...old, text: written });
            break;
          case "done":
            add(event.message);
            break;
          case "error":
            setError(event);
        }
      }
    } catch (problem) {
      if (!controller.signal.aborted) setError(problem);
    }
    if (abort.current !== controller) return;
    abort.current = null;
    setLive(null);
    // After a stop or an error, show what the server kept of the answer.
    if (asked) setTimeout(() => refresh().catch(() => {}), controller.signal.aborted ? 300 : 0);
  };

  const write = (kind: NoteKind) => {
    const names = selected.length === 1 ? selected[0]!.name : title;
    const note = { kind, title: `${t.kinds[kind]}: ${names}`.slice(0, 200), source_ids: selectedIds, language };
    attempt(api.writeNote(id, note));
  };

  const save = async (message: Message) => {
    const at = notebook.messages.findIndex((m) => m.id === message.id);
    const question = notebook.messages[at - 1]?.content ?? message.content;
    await api.saveAnswer(id, question.slice(0, 200), message.id);
    await refresh();
  };

  const openSource = (source: Source | Citation) => {
    setSide((old) => ({ show: "reader", source, from: old.show === "reader" ? old.from : old }));
    setTab("notes");
  };

  const back = () => {
    if (side.show !== "reader") return setSide({ show: "notes" });
    setSide(side.from);
    if (side.from.show === "notes") setTab((old) => (old === "notes" ? "chat" : old));
  };

  const erase = (kind: "source" | "note", item: { id: string; name: string }) =>
    setConfirm({
      title: kind === "source" ? t.delete_source(item.name) : t.delete_note(item.name),
      text: kind === "source" ? t.delete_source_text : t.delete_note_text,
      action: t.delete,
      run: () => {
        setSide({ show: "notes" });
        attempt(kind === "source" ? api.deleteSource(item.id) : api.deleteNote(item.id));
      },
    });

  const openNote = side.show === "note" ? notebook.notes.find((n) => n.id === side.id) : undefined;
  const isEmpty = !notebook.sources.length && !uploads.length && !notebook.messages.length && !live;
  const pane = (name: Tab) => (tab === name ? "" : "max-lg:hidden");
  const wide = side.show !== "notes";

  return (
    <div className="flex h-full flex-col">
      <title>{`${title} | ChatDoc+`}</title>
      <header className="flex h-14 flex-none items-center gap-1 border-b border-line px-2 sm:px-3">
        <IconButton label={t.back_home} onClick={props.onHome}>
          <ArrowLeft size={18} />
        </IconButton>
        <TitleField
          key={notebook.title}
          title={notebook.title}
          onRename={(value) => attempt(api.renameNotebook(id, value))}
        />
        {notebook.messages.length > 0 && !live && (
          <IconButton
            label={t.clear_chat}
            onClick={() =>
              setConfirm({
                title: t.clear_chat_title,
                text: t.clear_chat_text,
                action: t.clear_chat,
                run: () => attempt(api.clearMessages(id)),
              })
            }
          >
            <Eraser size={17} />
          </IconButton>
        )}
        <Preferences
          status={props.status}
          setLanguage={props.setLanguage}
          onModel={(model) => api.setModel(model).then(props.refreshStatus, setError)}
        />
      </header>

      <nav className="grid flex-none grid-cols-3 border-b border-line lg:hidden">
        {(["sources", "chat", "notes"] as const).map((name) => (
          <button
            key={name}
            type="button"
            aria-current={tab === name}
            onClick={() => setTab(name)}
            className="border-b-2 border-transparent py-2.5 text-soft aria-[current=true]:border-ink aria-[current=true]:font-bold aria-[current=true]:text-ink"
          >
            {t[name]}
          </button>
        ))}
      </nav>

      <div
        className={`grid min-h-0 flex-1 max-lg:grid-cols-1 ${wide ? "lg:grid-cols-[16rem_minmax(0,1fr)_minmax(0,1fr)] xl:grid-cols-[18rem_minmax(0,1fr)_32rem]" : "lg:grid-cols-[18rem_minmax(0,1fr)_18rem]"}`}
      >
        <aside
          aria-label={t.sources}
          className={`min-h-0 border-line lg:border-r lg:bg-desk ${pane("sources")}`}
        >
          <Sources
            status={props.status}
            sources={notebook.sources}
            uploads={uploads}
            excluded={excluded}
            onExclude={setExcluded}
            onFiles={upload}
            onText={(name, text) => attempt(api.addText(id, name, text))}
            onOpen={openSource}
            onRetry={(source) => attempt(api.retrySource(source.id))}
            onDelete={(source) => erase("source", source)}
            onDismiss={({ key }) => setUploads((old) => old.filter((u) => u.key !== key))}
          />
        </aside>
        <main className={`relative min-h-0 ${pane("chat")}`}>
          <Chat
            title={title}
            messages={notebook.messages}
            live={live}
            error={error}
            sources={notebook.sources}
            selected={selected}
            setup={
              <>
                <Setup status={props.status} />
                {isEmpty && <DropZone status={props.status} over={over} onFiles={upload} />}
              </>
            }
            onAsk={ask}
            onStop={() => abort.current?.abort()}
            onDismissError={() => setError(null)}
            onCite={openSource}
            onSave={save}
          />
          {over && !isEmpty && (
            <div className="pointer-events-none absolute inset-3 grid place-items-center border-2 border-dashed border-ink bg-(--hl-0) p-6 text-center text-xl font-bold">
              {t.drop_now}
            </div>
          )}
        </main>
        <aside
          aria-label={t.notes}
          className={`min-h-0 border-line lg:border-l ${wide ? "" : "lg:bg-desk"} ${pane("notes")}`}
        >
          {side.show === "reader" ? (
            <Reader source={side.source} onBack={back} />
          ) : openNote ? (
            <NoteView note={openNote} onBack={back} onCite={openSource} />
          ) : (
            <Notes
              notes={notebook.notes}
              canWrite={selected.length > 0}
              onWrite={write}
              onOpen={(note) => setSide({ show: "note", id: note.id })}
              onDelete={(note) => erase("note", { id: note.id, name: note.title })}
            />
          )}
        </aside>
      </div>
      {confirm && <Confirm ask={confirm} onClose={() => setConfirm(null)} />}
    </div>
  );
}

function TitleField(props: { title: string; onRename: (title: string) => void }) {
  const t = useText();
  const [value, setValue] = useState(props.title);
  const save = () => {
    const title = value.trim();
    if (title && title !== props.title) props.onRename(title);
    else setValue(props.title);
  };
  return (
    <input
      aria-label={t.rename}
      title={t.rename}
      maxLength={200}
      placeholder={t.untitled}
      value={value}
      onChange={(e) => setValue(e.target.value)}
      onBlur={save}
      onKeyDown={(e) => {
        if (e.key === "Enter") e.currentTarget.blur();
        if (e.key === "Escape") setValue(props.title);
      }}
      className="min-w-0 flex-1 truncate rounded bg-transparent px-2 py-1 font-bold hover:bg-line/60 focus:bg-paper"
    />
  );
}
