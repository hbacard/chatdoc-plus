import { Check, Copy, X } from "lucide-react";
import {
  type ButtonHTMLAttributes,
  type CSSProperties,
  type ReactNode,
  useEffect,
  useRef,
  useState,
} from "react";
import { type Language, useLanguage, useText } from "../i18n";
import type { Status } from "../types";

/** Sets the highlighter of a source for everything inside an element. */
export const highlighter = (color: number) => ({ "--hl": `var(--hl-${color})` }) as CSSProperties;

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement>;

export function IconButton({ label, ...props }: ButtonProps & { label: string }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      {...props}
      className={`grid size-8 flex-none place-items-center rounded text-soft hover:bg-line/60 hover:text-ink ${props.className ?? ""}`}
    />
  );
}

export function Button({ primary, ...props }: ButtonProps & { primary?: boolean }) {
  const look = primary
    ? "bg-ink text-paper hover:bg-ink/85"
    : "border border-line bg-paper hover:border-soft";
  return (
    <button
      type="button"
      {...props}
      className={`inline-flex items-center justify-center gap-2 rounded px-3.5 py-2 font-medium disabled:opacity-40 ${look} ${props.className ?? ""}`}
    />
  );
}

export function Dialog(props: { title: string; onClose: () => void; children: ReactNode }) {
  const t = useText();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      onClose={props.onClose}
      aria-label={props.title}
      className="w-[min(34rem,calc(100vw-2rem))] rounded-md bg-paper p-6 text-ink"
    >
      <div className="mb-3 flex items-start justify-between gap-4">
        <h2 className="text-lg font-bold wrap-anywhere">{props.title}</h2>
        <IconButton label={t.close} onClick={props.onClose} className="-mt-1 -mr-2">
          <X size={18} />
        </IconButton>
      </div>
      {props.children}
    </dialog>
  );
}

export type Confirmation = { title: string; text: string; action: string; run: () => void };

export function Confirm({ ask, onClose }: { ask: Confirmation; onClose: () => void }) {
  const t = useText();
  return (
    <Dialog title={ask.title} onClose={onClose}>
      <p className="text-soft">{ask.text}</p>
      <div className="mt-6 flex justify-end gap-2">
        <Button autoFocus onClick={onClose}>
          {t.cancel}
        </Button>
        <Button
          primary
          onClick={() => {
            onClose();
            ask.run();
          }}
        >
          {ask.action}
        </Button>
      </div>
    </Dialog>
  );
}

export function CopyButton({ text, label }: { text: string; label?: string }) {
  const t = useText();
  const [done, setDone] = useState(false);
  const copy = async () => {
    await navigator.clipboard.writeText(text);
    setDone(true);
    setTimeout(() => setDone(false), 1500);
  };
  const icon = done ? <Check size={16} /> : <Copy size={16} />;
  if (!label) {
    return (
      <IconButton label={done ? t.copied : t.copy} onClick={copy}>
        {icon}
      </IconButton>
    );
  }
  return (
    <button type="button" onClick={copy} className="inline-flex items-center gap-1.5 hover:text-ink">
      {icon} {done ? t.copied : label}
    </button>
  );
}

/** Model and language, at the top right of every screen. */
export function Preferences(props: {
  status: Status | null;
  setLanguage: (language: Language) => void;
  onModel: (model: string) => void;
}) {
  const t = useText();
  const language = useLanguage();
  const { status } = props;
  const look = "h-8 rounded bg-transparent px-1.5 text-sm text-soft hover:bg-line/60 hover:text-ink";
  return (
    <div className="flex min-w-0 items-center gap-1">
      {status && status.chat_models.length > 0 && (
        <select
          aria-label={t.model}
          title={t.model}
          value={status.chat_model ?? ""}
          onChange={(e) => props.onModel(e.target.value)}
          className={`${look} max-w-32 min-w-0 truncate sm:max-w-56`}
        >
          {status.chat_model && !status.chat_models.includes(status.chat_model) && (
            <option>{status.chat_model}</option>
          )}
          {status.chat_models.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      )}
      <select
        aria-label={t.language}
        title={t.language}
        value={language}
        onChange={(e) => props.setLanguage(e.target.value as Language)}
        className={look}
      >
        <option value="en">English</option>
        <option value="fr">Français</option>
      </select>
    </div>
  );
}
