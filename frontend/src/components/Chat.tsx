import { ArrowUp, BookmarkPlus, Check, Square, X } from "lucide-react";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { errorText, useText } from "../i18n";
import type { Citation, Message, Source } from "../types";
import { Answer } from "./Answer";
import { CopyButton, highlighter, IconButton } from "./ui";

/** The answer being written. */
export type Live = { steps: string[]; text: string; thinking: boolean };

export function Chat(props: {
  title: string;
  messages: Message[];
  live: Live | null;
  error: unknown;
  sources: Source[];
  selected: Source[];
  setup: ReactNode;
  onAsk: (question: string) => void;
  onStop: () => void;
  onDismissError: () => void;
  onCite: (citation: Citation) => void;
  onSave: (message: Message) => Promise<void>;
}) {
  const t = useText();
  const { messages, live, selected } = props;
  const scroller = useRef<HTMLDivElement>(null);
  const following = useRef(true);

  // Follow the answer, unless the user scrolled up to read.
  useEffect(() => {
    const element = scroller.current;
    if (element && following.current && (messages.length || live)) {
      element.scrollTop = element.scrollHeight;
    }
  }, [messages, live, props.error]);

  const ask = (question: string) => {
    following.current = true;
    props.onAsk(question);
  };

  return (
    <div className="flex h-full flex-col">
      <div
        ref={scroller}
        onScroll={(e) => {
          const { scrollHeight, scrollTop, clientHeight } = e.currentTarget;
          following.current = scrollHeight - scrollTop - clientHeight < 60;
        }}
        className="min-h-0 flex-1 overflow-y-auto"
      >
        <div className="mx-auto max-w-[44rem] space-y-7 px-4 py-8 sm:px-6">
          {props.setup}
          {messages.length === 0 && !live && (
            <Overview title={props.title} sources={selected} onAsk={ask} />
          )}
          {messages.map((message) =>
            message.role === "user" ? (
              <Question key={message.id} text={message.content} />
            ) : (
              <article key={message.id}>
                <Answer text={message.content} citations={message.citations} onCite={props.onCite} />
                <div className="mt-3 flex gap-5 text-sm text-soft">
                  <SaveButton onSave={() => props.onSave(message)} />
                  <CopyButton text={message.content} label={t.copy} />
                </div>
              </article>
            ),
          )}
          {live && (
            <div aria-live="polite">
              {!live.text && (
                <ul className="space-y-1 text-soft">
                  {live.steps.map((step, i) => {
                    const current = i === live.steps.length - 1 && !live.thinking;
                    return (
                      <li key={i} className={`wrap-anywhere ${current ? "waiting" : ""}`}>
                        {step}
                      </li>
                    );
                  })}
                  {(live.thinking || !live.steps.length) && <li className="waiting">{t.thinking}</li>}
                </ul>
              )}
              {live.text && <Answer text={live.text} citations={[]} onCite={() => {}} />}
            </div>
          )}
          {props.error !== null && (
            <div role="alert" className="flex items-start gap-2 text-alert">
              <p className="flex-1 pt-1 wrap-anywhere">{errorText(t, props.error)}</p>
              <IconButton label={t.close} onClick={props.onDismissError}>
                <X size={16} />
              </IconButton>
            </div>
          )}
        </div>
      </div>
      <Composer
        busy={live !== null}
        placeholder={props.sources.length ? t.ask : t.ask_free}
        hint={
          selected.length
            ? t.selection(selected.length, props.sources.length)
            : t.no_selection
        }
        onAsk={ask}
        onStop={props.onStop}
      />
    </div>
  );
}

function Question({ text }: { text: string }) {
  return (
    <div className="flex justify-end">
      <p className="max-w-[85%] rounded-md rounded-br-none bg-desk px-4 py-2.5 whitespace-pre-wrap wrap-anywhere">
        {text}
      </p>
    </div>
  );
}

function SaveButton({ onSave }: { onSave: () => Promise<void> }) {
  const t = useText();
  const [saved, setSaved] = useState(false);
  return (
    <button
      type="button"
      disabled={saved}
      onClick={() => onSave().then(() => setSaved(true))}
      className="inline-flex items-center gap-1.5 hover:text-ink"
    >
      {saved ? <Check size={16} /> : <BookmarkPlus size={16} />}
      {saved ? t.saved : t.save_note}
    </button>
  );
}

/** Before the first question: what the sources are about, and what to ask. */
function Overview(props: { title: string; sources: Source[]; onAsk: (question: string) => void }) {
  const t = useText();
  const summaries = props.sources.filter((s) => s.summary).slice(0, 4);
  // One question from each source, then the second of each, and so on.
  const questions = [0, 1, 2]
    .flatMap((i) => props.sources.map((s) => s.questions[i]))
    .filter((q) => q !== undefined)
    .slice(0, 3);
  return (
    <div className="space-y-8">
      <h1 className="text-3xl font-bold tracking-tight text-balance wrap-anywhere">{props.title}</h1>
      {summaries.map((source) => (
        <section key={source.id} style={highlighter(source.color)}>
          {summaries.length > 1 && (
            <h2 className="mb-1 font-bold wrap-anywhere">
              <mark>{source.name}</mark>
            </h2>
          )}
          <p className="leading-relaxed">{source.summary}</p>
        </section>
      ))}
      {questions.length > 0 && (
        <section>
          <h2 className="mb-1 font-bold">{t.try_asking}</h2>
          <ul className="divide-y divide-line border-y border-line">
            {questions.map((question) => (
              <li key={question}>
                <button
                  type="button"
                  onClick={() => props.onAsk(question)}
                  className="w-full py-2.5 text-left text-pen hover:underline"
                >
                  {question}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function Composer(props: {
  busy: boolean;
  placeholder: string;
  hint: string;
  onAsk: (question: string) => void;
  onStop: () => void;
}) {
  const t = useText();
  const [text, setText] = useState("");
  const submit = () => {
    if (props.busy || !text.trim()) return;
    props.onAsk(text.trim());
    setText("");
  };
  return (
    <form
      className="mx-auto w-full max-w-[44rem] flex-none px-4 pb-4 sm:px-6"
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
    >
      <div className="flex items-end gap-2 rounded-md border border-soft/60 bg-paper p-2 focus-within:border-pen focus-within:ring-1 focus-within:ring-pen">
        <textarea
          rows={1}
          autoFocus
          aria-label={props.placeholder}
          placeholder={props.placeholder}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            // isComposing: Enter also validates a character being typed with an input method.
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submit();
            }
          }}
          className="field-sizing-content max-h-48 min-h-9 flex-1 resize-none bg-transparent px-2 py-1.5 outline-none placeholder:text-soft"
        />
        {props.busy ? (
          <button
            type="button"
            aria-label={t.stop}
            title={t.stop}
            onClick={props.onStop}
            className="grid size-9 flex-none place-items-center rounded bg-ink text-paper"
          >
            <Square size={14} fill="currentColor" />
          </button>
        ) : (
          <button
            type="submit"
            aria-label={t.send}
            title={t.send}
            disabled={!text.trim()}
            className="grid size-9 flex-none place-items-center rounded bg-ink text-paper disabled:opacity-30"
          >
            <ArrowUp size={18} />
          </button>
        )}
      </div>
      <p className="mt-2 text-sm text-soft">{props.hint}</p>
    </form>
  );
}
