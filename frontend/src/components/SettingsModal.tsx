import { useState } from "react";
import { X } from "lucide-react";

import { copy } from "../lib/i18n";
import type { Language } from "../types";

interface SettingsModalProps {
  lang: Language;
  currentKey: string;
  hasServerKey: boolean;
  onClose: () => void;
  onSaveKey: (key: string) => void;
}

export function SettingsModal({
  lang,
  currentKey,
  hasServerKey,
  onClose,
  onSaveKey,
}: SettingsModalProps) {
  const t = copy[lang];
  const [draft, setDraft] = useState(currentKey);

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>{t.modalTitle}</h2>
          <button type="button" className="btn btn-ghost btn-icon" onClick={onClose}>
            <X size={16} />
          </button>
        </div>
        <div className="modal-body">
          {hasServerKey && (
            <p className="help-text" style={{ color: "var(--accent-ink)", fontWeight: 600 }}>
              {t.serverKeyActive}
            </p>
          )}
          <label htmlFor="gemini-session-key">{t.apiKeyLabel}</label>
          <input
            id="gemini-session-key"
            type="password"
            autoComplete="off"
            placeholder="AIza..."
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <p className="help-text">{t.apiKeyHelp}</p>
        </div>
        <div className="modal-footer">
          {currentKey && (
            <button
              type="button"
              className="btn"
              onClick={() => {
                onSaveKey("");
                onClose();
              }}
            >
              {t.clearKey}
            </button>
          )}
          <button type="button" className="btn" onClick={onClose}>
            {t.cancel}
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              onSaveKey(draft.trim());
              onClose();
            }}
          >
            {t.save}
          </button>
        </div>
      </div>
    </div>
  );
}
