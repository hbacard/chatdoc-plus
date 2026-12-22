import type { Link, PhrasingContent, Root } from "mdast";
import { memo } from "react";
import Markdown from "react-markdown";
import rehypeKatex from "rehype-katex";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import { visit } from "unist-util-visit";
import { useText } from "../i18n";
import type { Citation } from "../types";
import { highlighter } from "./ui";

const CITATION = /\[(\d+(?:\s*[,;]\s*\d+)*)\]/g;

/** Turn [1] or [1, 2] into links. Code and formulas are other kinds of nodes, so they are safe. */
function remarkCitations() {
  return (tree: Root) =>
    visit(tree, "text", (node, index, parent) => {
      if (!parent || index === undefined || parent.type === "link") return;
      const parts: PhrasingContent[] = [];
      let end = 0;
      for (const match of node.value.matchAll(CITATION)) {
        parts.push({ type: "text", value: node.value.slice(end, match.index) });
        for (const n of match[1]!.match(/\d+/g)!) {
          const link: Link = { type: "link", url: `#cite-${n}`, children: [{ type: "text", value: n }] };
          parts.push(link);
        }
        end = match.index + match[0].length;
      }
      if (!parts.length) return;
      parts.push({ type: "text", value: node.value.slice(end) });
      parent.children.splice(index, 1, ...parts);
      return index + parts.length;
    });
}

/** Models write formulas as \(x\), \[x\] or $x$. Only $$x$$ is safe to parse next to prices. */
function normalizeMath(text: string): string {
  return text.replace(
    /(```[\s\S]*?(?:```|$)|`[^`\n]*`|\$\$[\s\S]*?\$\$)|\\\[([\s\S]*?)\\\]|\\\((.*?)\\\)|\$(?!\s)([^$\n]+?)(?<!\s)\$(?!\d)/g,
    (all, skip, block, round, dollar) => {
      if (skip) return all;
      return block !== undefined ? `\n$$$$\n${block.trim()}\n$$$$\n` : `$$$$${round ?? dollar}$$$$`;
    },
  );
}

export const Answer = memo(function Answer(props: {
  text: string;
  citations: Citation[];
  onCite: (citation: Citation) => void;
}) {
  const t = useText();
  return (
    <div className="prose">
      <Markdown
        remarkPlugins={[remarkGfm, [remarkMath, { singleDollarTextMath: false }], remarkCitations]}
        rehypePlugins={[rehypeKatex]}
        components={{
          // A document could make the model write an image address that leaks data: never load any.
          img: ({ alt }) => <>{alt}</>,
          a: ({ href, children }) => {
            if (!href?.startsWith("#cite-")) {
              return (
                <a href={href} className="link" target="_blank" rel="noreferrer">
                  {children}
                </a>
              );
            }
            const n = Number(href.slice(6));
            const citation = props.citations.find((c) => c.n === n);
            if (!citation) return <span className="cite">{n}</span>;
            const { source_name, unit, page } = citation;
            const label = t.citation(n, source_name, t.unit[unit], page);
            return (
              <button
                type="button"
                className="cite"
                style={highlighter(citation.color)}
                aria-label={label}
                title={`${source_name}, ${t.unit[unit]} ${page}`}
                onClick={() => props.onCite(citation)}
              >
                {n}
              </button>
            );
          },
        }}
      >
        {normalizeMath(props.text)}
      </Markdown>
    </div>
  );
});
