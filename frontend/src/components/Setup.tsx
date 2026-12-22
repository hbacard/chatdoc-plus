import { useText } from "../i18n";
import type { Problem, Status } from "../types";
import { CopyButton } from "./ui";

/** What is missing for the app to work, and the exact step that fixes it. */
export function Setup({ status }: { status: Status | null }) {
  const t = useText();
  if (!status?.problems.length) return null;

  const fix = ({ code, detail }: Problem) => {
    const command = (text: string) => (
      <>
        <p>{t.fixes.pull}</p>
        <Command text={text} />
      </>
    );
    switch (code) {
      case "llm_unreachable":
        return (
          <>
            {/localhost:11434|127\.0\.0\.1:11434/.test(detail) && <p>{t.fixes.ollama_start}</p>}
            <p>{t.fixes.check_url}</p>
            <Command text={detail} />
          </>
        );
      case "embed_unreachable":
        return (
          <>
            <p>{t.fixes.check_url}</p>
            <Command text={detail} />
          </>
        );
      case "llm_auth":
        return <p>{t.fixes.check_key}</p>;
      case "no_model":
        return status.is_ollama && command("ollama pull qwen3.5:9b");
      case "model_missing":
      case "embed_model_missing":
        return status.is_ollama ? command(`ollama pull ${detail}`) : <p>{detail}</p>;
      case "small_context":
        return <p>{t.fixes.context(detail)}</p>;
      default:
        return <p>{detail}</p>;
    }
  };

  return (
    <div role="status" className="space-y-4 border-l-4 border-(--hl-0) bg-desk px-4 py-3">
      {status.problems.map((problem) => (
        <div key={problem.code} className="space-y-1 text-soft">
          <h2 className="font-bold text-ink">{t.problems[problem.code] ?? problem.code}</h2>
          {fix(problem)}
        </div>
      ))}
    </div>
  );
}

function Command({ text }: { text: string }) {
  return (
    <div className="flex items-center gap-1">
      <code className="min-w-0 overflow-x-auto bg-paper px-2 py-1 whitespace-nowrap text-ink">
        {text}
      </code>
      <CopyButton text={text} />
    </div>
  );
}
