import { useEffect, useRef, useState } from "react";
import { useText } from "../i18n";
import type { Status } from "../types";
import { Button } from "./ui";

/** True while files are dragged over the window. Dropping them anywhere works. */
export function useFileDrop(onFiles: (files: File[]) => void) {
  const [over, setOver] = useState(false);
  const callback = useRef(onFiles);
  callback.current = onFiles;
  useEffect(() => {
    let depth = 0;
    const hasFiles = (e: DragEvent) => e.dataTransfer?.types.includes("Files");
    const enter = (e: DragEvent) => {
      if (hasFiles(e)) setOver(++depth > 0);
    };
    const leave = (e: DragEvent) => {
      if (hasFiles(e)) setOver(--depth > 0);
    };
    const allow = (e: DragEvent) => {
      if (hasFiles(e)) e.preventDefault();
    };
    const drop = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      depth = 0;
      setOver(false);
      callback.current([...e.dataTransfer!.files]);
    };
    addEventListener("dragenter", enter);
    addEventListener("dragleave", leave);
    addEventListener("dragover", allow);
    addEventListener("drop", drop);
    return () => {
      removeEventListener("dragenter", enter);
      removeEventListener("dragleave", leave);
      removeEventListener("dragover", allow);
      removeEventListener("drop", drop);
    };
  }, []);
  return over;
}

export function useFilePicker(status: Status | null, onFiles: (files: File[]) => void) {
  const ref = useRef<HTMLInputElement>(null);
  const input = (
    <input
      ref={ref}
      type="file"
      multiple
      hidden
      accept={status?.file_types.join(",")}
      onChange={(e) => {
        const files = [...(e.target.files ?? [])];
        e.target.value = ""; // so that the same file can be picked again
        if (files.length) onFiles(files);
      }}
    />
  );
  return { input, pick: () => ref.current?.click() };
}

export function DropZone(props: {
  status: Status | null;
  over: boolean;
  onFiles: (files: File[]) => void;
}) {
  const t = useText();
  const { input, pick } = useFilePicker(props.status, props.onFiles);
  const look = props.over ? "border-ink bg-(--hl-0)" : "border-soft/60 bg-desk";
  return (
    <div className={`border-2 border-dashed px-6 py-12 text-center transition-colors ${look}`}>
      {input}
      <p className="text-2xl font-bold tracking-tight text-balance">{t.drop}</p>
      <p className="mt-1.5 text-soft">
        {t.types("PDF, Word, PowerPoint, Markdown, HTML, CSV", props.status?.max_upload_mb ?? 200)}
      </p>
      <Button primary className="mt-5" onClick={pick}>
        {t.choose}
      </Button>
    </div>
  );
}
