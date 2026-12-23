import { useState, type FormEvent } from "react";
import { FileBarChart2, Search } from "lucide-react";

import { copy } from "../lib/i18n";
import type { Language } from "../types";

interface QueryBarProps {
  lang: Language;
  suggestedPrompts: string[];
  querying: boolean;
  reporting: boolean;
  onRunQuery: (question: string) => void;
  onGenerateReport: () => void;
}

export function QueryBar({
  lang,
  suggestedPrompts,
  querying,
  reporting,
  onRunQuery,
  onGenerateReport,
}: QueryBarProps) {
  const t = copy[lang];
  const [question, setQuestion] = useState("");

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || querying) return;
    onRunQuery(trimmed);
  };

  return (
    <section className="query-card">
      <form className="query-row" onSubmit={handleSubmit}>
        <input
          id="analytics-question-input"
          className="query-input"
          type="text"
          placeholder={t.askPlaceholder}
          value={question}
          disabled={querying}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button
          id="btn-run-query"
          type="submit"
          className="btn btn-primary"
          disabled={querying || !question.trim()}
        >
          {querying ? <span className="spinner" /> : <Search size={15} />}
          {querying ? t.running : t.runQuery}
        </button>
        <button
          id="btn-generate-report"
          type="button"
          className="btn"
          disabled={reporting}
          onClick={onGenerateReport}
        >
          {reporting ? <span className="spinner" /> : <FileBarChart2 size={15} />}
          {reporting ? t.generatingReport : t.execReport}
        </button>
      </form>

      {suggestedPrompts.length > 0 && (
        <div className="prompt-chips">
          {suggestedPrompts.map((prompt) => (
            <button
              key={prompt}
              type="button"
              className="chip"
              disabled={querying}
              onClick={() => {
                setQuestion(prompt);
                onRunQuery(prompt);
              }}
            >
              {prompt}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
