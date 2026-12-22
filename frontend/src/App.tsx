import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { Home } from "./components/Home";
import { NotebookView } from "./components/NotebookView";
import { initialLanguage, type Language, LanguageContext } from "./i18n";
import type { Status } from "./types";

const notebookInUrl = () => location.pathname.match(/^\/n\/([\w-]+)/)?.[1] ?? null;

export function App() {
  const [language, setLanguage] = useState<Language>(initialLanguage);
  const [notebook, setNotebook] = useState(notebookInUrl);
  const [status, setStatus] = useState<Status | null>(null);
  const [pending, setPending] = useState<File[]>([]); // dropped on the home page

  useEffect(() => {
    document.documentElement.lang = language;
    localStorage.setItem("language", language);
  }, [language]);

  useEffect(() => {
    const onPop = () => setNotebook(notebookInUrl());
    addEventListener("popstate", onPop);
    return () => removeEventListener("popstate", onPop);
  }, []);

  const refreshStatus = useCallback(() => {
    api.status().then(setStatus, () => {});
  }, []);

  // While something is missing, keep checking, so that the advice goes away once it is followed.
  const hasProblems = status === null || status.problems.length > 0;
  useEffect(() => {
    refreshStatus();
    const timer = setInterval(refreshStatus, hasProblems ? 4000 : 60000);
    return () => clearInterval(timer);
  }, [refreshStatus, hasProblems]);

  const open = (id: string | null, files: File[] = []) => {
    history.pushState(null, "", id ? `/n/${id}` : "/");
    setPending(files);
    setNotebook(id);
  };

  const shared = { status, refreshStatus, setLanguage };
  return (
    <LanguageContext value={language}>
      {notebook ? (
        <NotebookView
          key={notebook}
          id={notebook}
          initialFiles={pending}
          onHome={() => open(null)}
          {...shared}
        />
      ) : (
        <Home onOpen={open} {...shared} />
      )}
    </LanguageContext>
  );
}
