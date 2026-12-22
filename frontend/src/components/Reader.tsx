import { ArrowLeft } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { errorText, useText } from "../i18n";
import type { Citation, Source } from "../types";
import { highlighter, IconButton } from "./ui";

type Page = { number: number; text: string };

/** Shows Markdown headings in bold, without changing anything else. */
function Text({ children }: { children: string }) {
  return children
    .split(/^(#{1,6} .*)$/m)
    .map((piece, i) => (i % 2 ? <b key={i}>{piece.replace(/^#+ /, "")}</b> : piece));
}

/** The text of a source, open at the cited passage. */
export function Reader(props: { source: Source | Citation; onBack: () => void }) {
  const t = useText();
  const citation = "start" in props.source ? props.source : null;
  const source = {
    id: citation ? citation.source_id : (props.source as Source).id,
    name: citation ? citation.source_name : (props.source as Source).name,
    unit: props.source.unit,
    color: props.source.color,
  };
  const [pages, setPages] = useState<Page[] | null>(null);
  const [error, setError] = useState<{ code?: string } | null>(null);
  const passage = useRef<HTMLElement>(null);

  useEffect(() => {
    setPages(null);
    setError(null);
    let current = true;
    api.pages(source.id).then(
      (result) => current && setPages(result),
      (problem) => current && setError(problem),
    );
    return () => {
      current = false;
    };
  }, [source.id]);

  useEffect(() => {
    passage.current?.scrollIntoView({ block: "center" });
  }, [pages, citation]);

  return (
    <div className="flex h-full flex-col bg-paper" style={highlighter(source.color)}>
      <div className="flex h-12 flex-none items-center gap-2 border-b border-line px-2">
        <IconButton label={t.back} onClick={props.onBack}>
          <ArrowLeft size={18} />
        </IconButton>
        <h2 className="min-w-0 truncate font-bold" title={source.name}>
          {source.name}
        </h2>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto px-5 pb-10">
        {!pages && !error && <p className="waiting py-5 text-soft">{t.loading}</p>}
        {error && !(citation && error.code === "not_found") && (
          <p className="py-5 text-alert">{errorText(t, error)}</p>
        )}
        {error?.code === "not_found" && citation && (
          <div className="space-y-3 py-5">
            <p className="text-soft">{t.source_gone}</p>
            <p className="font-serif leading-relaxed whitespace-pre-wrap wrap-anywhere">
              <mark>{citation.text}</mark>
            </p>
          </div>
        )}
        {pages?.map((page) => (
          // Pages out of sight are not laid out, so that a long book opens at once.
          <section
            key={page.number}
            className={citation?.page === page.number ? "" : "[content-visibility:auto] [contain-intrinsic-size:auto_40rem]"}
          >
            <h3 className="mt-6 mb-3 border-b border-line pb-1 text-sm text-soft">
              {t.unit[source.unit]} {page.number}
            </h3>
            <p className="font-serif leading-relaxed whitespace-pre-wrap wrap-anywhere">
              {citation?.page === page.number ? (
                <>
                  <Text>{page.text.slice(0, citation.start)}</Text>
                  <mark ref={passage}>
                    <Text>{page.text.slice(citation.start, citation.stop)}</Text>
                  </mark>
                  <Text>{page.text.slice(citation.stop)}</Text>
                </>
              ) : (
                <Text>{page.text}</Text>
              )}
            </p>
          </section>
        ))}
      </div>
    </div>
  );
}
