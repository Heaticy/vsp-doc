import DOMPurify from "dompurify";
import { useContext, useEffect, useState, type MouseEvent } from "react";

import { highlightCode, supportedLanguage } from "./highlight";
import { SourceNavigation, navigateOnDoubleClick } from "./DocumentContext";

interface AsyncCodeProps {
  code: string;
  language: string;
  sourceLine?: number;
}

export function AsyncCode({ code, language, sourceLine }: AsyncCodeProps) {
  const navigate = useContext(SourceNavigation);
  const sourceProps = { "data-source-line": sourceLine, onDoubleClick: (event: MouseEvent) => navigateOnDoubleClick(event, navigate, sourceLine ?? 1) };
  const [html, setHtml] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    setHtml(null);
    setFailed(false);
    if (!supportedLanguage(language)) return;
    void highlightCode(code, language)
      .then((value) => {
        if (active && value) setHtml(DOMPurify.sanitize(value));
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
    };
  }, [code, language]);

  if (!html || failed) {
    return (
      <pre className="hd-code" data-language={language || "text"} {...sourceProps}>
        <code>{code}</code>
      </pre>
    );
  }
  return <div className="hd-code-highlight" {...sourceProps} dangerouslySetInnerHTML={{ __html: html }} />;
}
