import { ArrowLeft, Download, Trash2 } from "lucide-react";
import { errorText, useText } from "../i18n";
import type { Citation, Note, NoteKind } from "../types";
import { Answer } from "./Answer";
import { CopyButton, IconButton } from "./ui";

const KINDS: NoteKind[] = ["briefing", "study_guide", "faq", "timeline"];

export function Notes(props: {
  notes: Note[];
  canWrite: boolean;
  onWrite: (kind: NoteKind) => void;
  onOpen: (note: Note) => void;
  onDelete: (note: Note) => void;
}) {
  const t = useText();
  return (
    <div className="flex h-full flex-col">
      <h2 className="hidden h-12 flex-none items-center px-4 font-bold lg:flex">{t.notes}</h2>
      <div className="min-h-0 flex-1 overflow-y-auto pb-4">
        <section className="px-4 pt-3 pb-5 lg:pt-0">
          <h3 className="mb-2 text-sm text-soft">{t.write}</h3>
          <ul className="divide-y divide-line border border-line bg-paper">
            {KINDS.map((kind) => (
              <li key={kind}>
                <button
                  type="button"
                  disabled={!props.canWrite}
                  onClick={() => props.onWrite(kind)}
                  className="block w-full px-3 py-2 text-left enabled:hover:bg-(--hl-0) disabled:opacity-45"
                >
                  <span className="block font-medium">{t.kinds[kind]}</span>
                  <span className="block text-sm text-soft">{t.kinds_hint[kind]}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
        {!props.notes.length && <p className="px-4 text-soft">{t.no_notes}</p>}
        <ul>
          {props.notes.map((note) => (
            <li key={note.id} className="group flex items-start gap-2 px-4 py-2 hover:bg-line/40">
              <button
                type="button"
                disabled={note.status !== "ready"}
                onClick={() => props.onOpen(note)}
                className="min-w-0 flex-1 text-left"
              >
                <span className="line-clamp-2 leading-snug font-medium wrap-anywhere">
                  {note.title}
                </span>
                {note.status === "writing" && (
                  <span className="waiting text-sm text-soft">
                    {t.writing}
                    {note.progress > 0 && ` ${Math.round(note.progress * 100)} %`}
                  </span>
                )}
                {note.status === "error" && (
                  <span className="text-sm text-alert">
                    {errorText(t, { code: note.error ?? "", message: note.error ?? "" })}
                  </span>
                )}
              </button>
              <IconButton
                label={`${t.delete} ${note.title}`}
                className="size-6 group-hover:opacity-100 focus:opacity-100 pointer-fine:opacity-0"
                onClick={() => props.onDelete(note)}
              >
                <Trash2 size={15} />
              </IconButton>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

/** The note as a file: the passages become footnotes, so the references survive. */
function toMarkdown(note: Note, unit: (c: Citation) => string): string {
  const body = note.citations.length ? note.content.replace(/\[(\d+)\](?!\()/g, "[^$1]") : note.content;
  const references = note.citations.map((c) => `[^${c.n}]: ${c.source_name}, ${unit(c)} ${c.page}`);
  return [`# ${note.title}`, body, references.join("\n")].filter(Boolean).join("\n\n") + "\n";
}

export function NoteView(props: {
  note: Note;
  onBack: () => void;
  onCite: (citation: Citation) => void;
}) {
  const t = useText();
  const { note } = props;
  const markdown = toMarkdown(note, (c) => t.unit[c.unit]);
  const download = () => {
    const url = URL.createObjectURL(new Blob([markdown], { type: "text/markdown" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `${note.title.replace(/[\\/:*?"<>|]+/g, " ").trim().slice(0, 80)}.md`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <div className="flex h-full flex-col bg-paper">
      <div className="flex h-12 flex-none items-center gap-1 border-b border-line px-2">
        <IconButton label={t.back} onClick={props.onBack}>
          <ArrowLeft size={18} />
        </IconButton>
        <span className="flex-1" />
        <CopyButton text={markdown} />
        <IconButton label={t.download} onClick={download}>
          <Download size={16} />
        </IconButton>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5">
        <h2 className="mb-4 text-xl font-bold wrap-anywhere">{note.title}</h2>
        {note.coverage < 1 && (
          <p className="mb-4 border-l-4 border-(--hl-0) pl-3 text-sm text-soft">
            {t.coverage(Math.max(Math.round(note.coverage * 100), 1))}
          </p>
        )}
        <Answer text={note.content} citations={note.citations} onCite={props.onCite} />
      </div>
    </div>
  );
}
