import { Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { errorText, type Language, useLanguage, useText } from "../i18n";
import type { NotebookSummary, Status } from "../types";
import { DropZone, useFileDrop } from "./DropZone";
import { Setup } from "./Setup";
import { Button, Confirm, type Confirmation, IconButton, Preferences } from "./ui";

export function Home(props: {
  status: Status | null;
  refreshStatus: () => void;
  setLanguage: (language: Language) => void;
  onOpen: (id: string, files?: File[]) => void;
}) {
  const t = useText();
  const language = useLanguage();
  const [notebooks, setNotebooks] = useState<NotebookSummary[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [confirm, setConfirm] = useState<Confirmation | null>(null);

  const refresh = useCallback(() => {
    api.notebooks().then(setNotebooks, setError);
  }, []);
  useEffect(refresh, [refresh]);

  const create = (files: File[] = []) => {
    api.createNotebook().then(({ id }) => props.onOpen(id, files), setError);
  };
  const over = useFileDrop(create);
  const date = new Intl.DateTimeFormat(language, { day: "numeric", month: "long", year: "numeric" });

  return (
    <div className="h-full overflow-y-auto">
      <header className="flex h-14 items-center justify-between px-4 sm:px-6">
        <Logo />
        <Preferences
          status={props.status}
          setLanguage={props.setLanguage}
          onModel={(model) => api.setModel(model).then(props.refreshStatus, setError)}
        />
      </header>
      <main className="mx-auto max-w-3xl space-y-10 px-4 pt-[6vh] pb-16 sm:px-6">
        <h1 className="max-w-xl text-3xl leading-tight font-bold tracking-tight text-balance sm:text-4xl">
          {t.tagline}
        </h1>
        {error !== null && <p className="text-alert">{errorText(t, error)}</p>}
        <Setup status={props.status} />
        <div>
          <DropZone status={props.status} over={over} onFiles={create} />
          <p className="mt-3 text-sm text-soft">{t.private}</p>
        </div>
        {notebooks !== null && notebooks.length > 0 && (
          <section>
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-lg font-bold">{t.notebooks}</h2>
              <Button onClick={() => create()}>
                <Plus size={16} /> {t.new_notebook}
              </Button>
            </div>
            <ul className="divide-y divide-line border-y border-line">
              {notebooks.map((notebook) => {
                const title = notebook.title || t.untitled;
                return (
                  <li key={notebook.id} className="flex items-center gap-2">
                    <a
                      href={`/n/${notebook.id}`}
                      onClick={(e) => {
                        if (e.metaKey || e.ctrlKey || e.shiftKey) return;
                        e.preventDefault();
                        props.onOpen(notebook.id);
                      }}
                      className="group flex min-w-0 flex-1 flex-col gap-x-6 py-3.5 sm:flex-row sm:items-baseline"
                    >
                      <span className="min-w-0 flex-1 truncate font-medium group-hover:underline">
                        {title}
                      </span>
                      <span className="flex gap-4 text-sm text-soft">
                        <span>{t.source_count(notebook.source_count)}</span>
                        <time dateTime={notebook.updated_at} className="sm:w-36 sm:text-right">
                          {date.format(new Date(notebook.updated_at))}
                        </time>
                      </span>
                    </a>
                    <IconButton
                      label={`${t.delete} ${title}`}
                      onClick={() =>
                        setConfirm({
                          title: t.delete_notebook(title),
                          text: t.delete_notebook_text,
                          action: t.delete,
                          run: () => api.deleteNotebook(notebook.id).then(refresh, setError),
                        })
                      }
                    >
                      <Trash2 size={16} />
                    </IconButton>
                  </li>
                );
              })}
            </ul>
          </section>
        )}
      </main>
      {confirm && <Confirm ask={confirm} onClose={() => setConfirm(null)} />}
    </div>
  );
}

export function Logo() {
  return (
    <span className="relative isolate px-0.5 text-lg font-bold tracking-tight">
      ChatDoc+
      <span className="absolute inset-x-0 bottom-0.5 -z-10 h-2.5 bg-(--hl-0)" />
    </span>
  );
}
