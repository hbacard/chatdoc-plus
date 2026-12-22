import { ClipboardPaste, FileUp, RotateCw, Trash2 } from "lucide-react";
import { useState } from "react";
import { errorText, useText } from "../i18n";
import type { Source, Status } from "../types";
import { useFilePicker } from "./DropZone";
import { Button, Dialog, highlighter, IconButton } from "./ui";

export type Upload = { key: string; name: string; error?: unknown };

export function Sources(props: {
  status: Status | null;
  sources: Source[];
  uploads: Upload[];
  excluded: Set<string>;
  onExclude: (excluded: Set<string>) => void;
  onFiles: (files: File[]) => void;
  onText: (title: string, text: string) => void;
  onOpen: (source: Source) => void;
  onRetry: (source: Source) => void;
  onDelete: (source: Source) => void;
  onDismiss: (upload: Upload) => void;
}) {
  const t = useText();
  const { input, pick } = useFilePicker(props.status, props.onFiles);
  const [pasting, setPasting] = useState(false);
  const { sources, uploads, excluded } = props;
  const ready = sources.filter((s) => s.status === "ready");
  const allChecked = ready.every((s) => !excluded.has(s.id));

  const toggle = (id: string) => {
    const next = new Set(excluded);
    if (!next.delete(id)) next.add(id);
    props.onExclude(next);
  };

  return (
    <div className="flex h-full flex-col">
      {input}
      <h2 className="hidden h-12 flex-none items-center px-4 font-bold lg:flex">{t.sources}</h2>
      <div className="flex gap-2 px-4 pt-3 pb-3 lg:pt-0">
        <Button className="flex-1 text-sm" onClick={pick}>
          <FileUp size={16} /> {t.add_files}
        </Button>
        <Button aria-label={t.paste_text} title={t.paste_text} onClick={() => setPasting(true)}>
          <ClipboardPaste size={16} />
        </Button>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto pb-4">
        {!sources.length && !uploads.length && <p className="px-4 text-soft">{t.no_sources}</p>}
        {ready.length > 1 && (
          <label className="flex items-center gap-3 px-4 py-2 text-sm text-soft">
            <input
              type="checkbox"
              className="source-check"
              style={{ "--hl": "var(--line)" } as React.CSSProperties}
              checked={allChecked}
              onChange={() => props.onExclude(new Set(allChecked ? ready.map((s) => s.id) : []))}
            />
            {t.all_sources}
          </label>
        )}
        <ul>
          {sources.map((source) => (
            <li
              key={source.id}
              style={highlighter(source.color)}
              className="group flex items-start gap-3 px-4 py-2 hover:bg-line/40"
            >
              <input
                type="checkbox"
                className="source-check mt-0.5"
                aria-label={source.name}
                disabled={source.status !== "ready"}
                checked={source.status === "ready" && !excluded.has(source.id)}
                onChange={() => toggle(source.id)}
              />
              <button
                type="button"
                title={t.open_source(source.name)}
                className="min-w-0 flex-1 text-left"
                onClick={() => props.onOpen(source)}
              >
                <span className="line-clamp-2 leading-snug wrap-anywhere">{source.name}</span>
                <SourceState source={source} />
              </button>
              <span className="flex flex-none pointer-fine:opacity-0 group-hover:opacity-100 focus-within:opacity-100">
                {source.status === "error" && (
                  <IconButton label={t.retry} className="size-6" onClick={() => props.onRetry(source)}>
                    <RotateCw size={15} />
                  </IconButton>
                )}
                <IconButton
                  label={`${t.delete} ${source.name}`}
                  className="size-6"
                  onClick={() => props.onDelete(source)}
                >
                  <Trash2 size={15} />
                </IconButton>
              </span>
            </li>
          ))}
          {uploads.map((upload) => (
            <li key={upload.key} className="px-4 py-2 pl-[2.9rem]">
              <span className="line-clamp-2 leading-snug wrap-anywhere">{upload.name}</span>
              {upload.error ? (
                <span className="text-sm">
                  <span className="text-alert">{errorText(t, upload.error)}</span>{" "}
                  <button type="button" className="underline" onClick={() => props.onDismiss(upload)}>
                    {t.close}
                  </button>
                </span>
              ) : (
                <span className="waiting text-sm text-soft">{t.adding}</span>
              )}
            </li>
          ))}
        </ul>
      </div>
      {pasting && (
        <PasteDialog
          onClose={() => setPasting(false)}
          onAdd={(title, text) => {
            setPasting(false);
            props.onText(title, text);
          }}
        />
      )}
    </div>
  );
}

function SourceState({ source }: { source: Source }) {
  const t = useText();
  if (source.status === "error") {
    return (
      <span className="block text-sm text-alert">
        {errorText(t, { code: source.error ?? undefined, message: source.error ?? "" })}
      </span>
    );
  }
  if (source.status === "indexing") {
    return (
      <span className="mt-1.5 block h-1 bg-line" role="progressbar" aria-label={t.indexing}>
        <span
          className="block h-full bg-ink transition-[width]"
          style={{ width: `${Math.max(source.progress * 100, 4)}%` }}
        />
      </span>
    );
  }
  const unit = source.page_count === 1 ? t.unit[source.unit] : t.units[source.unit];
  return (
    <span className="text-sm text-soft">
      {source.page_count} {unit}
    </span>
  );
}

function PasteDialog(props: { onClose: () => void; onAdd: (title: string, text: string) => void }) {
  const t = useText();
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const field = "mt-1 w-full rounded border border-line bg-paper px-3 py-2 font-normal";
  return (
    <Dialog title={t.paste_text} onClose={props.onClose}>
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          props.onAdd(title.trim(), text);
        }}
      >
        <label className="block font-medium">
          {t.paste_title}
          <input
            autoFocus
            maxLength={200}
            className={field}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
        </label>
        <label className="block font-medium">
          {t.paste_body}
          <textarea
            rows={10}
            className={`${field} resize-y`}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
        </label>
        <div className="flex justify-end">
          <Button primary type="submit" disabled={!title.trim() || !text.trim()}>
            {t.paste_add}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
