import React, { useState } from 'react';
import { AccessibleModal } from './AccessibleModal';
import { RetroButton } from './RetroUI';
import { ReportReason, submitReport } from '../lib/api';

const REASONS: { id: ReportReason; label: string }[] = [
  { id: 'harassment', label: 'Harassment or threats' },
  { id: 'spam', label: 'Spam or advertising' },
  { id: 'illegal', label: 'Illegal content' },
  { id: 'other', label: 'Something else' },
];

interface ReportModalProps {
  isOpen: boolean;
  reportToken: string | null;
  onClose: () => void;
  onReported: () => void;
}

export function ReportModal({ isOpen, reportToken, onClose, onReported }: ReportModalProps) {
  const [submitting, setSubmitting] = useState<ReportReason | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  const handleReport = async (reason: ReportReason) => {
    if (!reportToken || submitting) return;
    setSubmitting(reason);
    setError(null);
    try {
      await submitReport(reportToken, reason);
      setDone(true);
      onReported();
    } catch (err: any) {
      setError(err?.message || 'Could not submit the report.');
    } finally {
      setSubmitting(null);
    }
  };

  return (
    <AccessibleModal isOpen={isOpen} onClose={onClose} title="Report This Stranger">
      {done ? (
        <div className="space-y-4 font-term text-base">
          <p className="text-sm text-arcade-green">
            Report received. No message content was included. Thanks for helping keep the arcade safe.
          </p>
          <RetroButton type="button" onClick={onClose} className="w-full">
            CLOSE
          </RetroButton>
        </div>
      ) : (
        <div className="space-y-3 font-term text-base">
          <p className="text-xs text-arcade-muted leading-relaxed">
            Pick a reason. The server records only the category, the room id, and a one-way hash
            of your IP. It never sees what was said.
          </p>

          {error && (
            <div className="p-2.5 border-2 border-arcade-red text-arcade-red text-xs">{error}</div>
          )}

          <div className="space-y-2">
            {REASONS.map((reason) => (
              <button
                key={reason.id}
                type="button"
                disabled={!reportToken || submitting !== null}
                onClick={() => handleReport(reason.id)}
                className="w-full text-left retro-btn !normal-case !tracking-normal !text-xs !py-2.5 disabled:opacity-45"
              >
                {submitting === reason.id ? 'SUBMITTING...' : reason.label}
              </button>
            ))}
          </div>

          {!reportToken && (
            <p className="text-[11px] text-arcade-red">This match has no report token left.</p>
          )}

          <RetroButton type="button" onClick={onClose} className="w-full">
            CANCEL
          </RetroButton>
        </div>
      )}
    </AccessibleModal>
  );
}
