import React, { useState } from 'react';
import { AccessibleModal } from './AccessibleModal';
import { RetroButton } from './RetroUI';

interface AgeGateModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
}

export function AgeGateModal({ isOpen, onClose, onConfirm }: AgeGateModalProps) {
  const [isAdult, setIsAdult] = useState(false);
  const [understands, setUnderstands] = useState(false);
  const ready = isAdult && understands;

  return (
    <AccessibleModal isOpen={isOpen} onClose={onClose} title="Before You Quick Match">
      <div className="space-y-4 font-term text-base">
        <p className="text-sm text-arcade-text leading-relaxed">
          Quick Match pairs you with a <strong>random stranger</strong>. Conversations are
          end-to-end encrypted, but you are still responsible for your own safety.
        </p>

        <ul className="text-xs text-arcade-muted space-y-1.5">
          <li>- Never share your real name, address, school, or social handles.</li>
          <li>- Anyone can disconnect at any time. Nothing is stored after the room expires.</li>
          <li>- Use REPORT if someone harasses you; reports store no message content.</li>
          <li>- The server never sees plaintext and cannot moderate conversations.</li>
        </ul>

        <label className="flex items-start gap-2.5 cursor-pointer">
          <input
            type="checkbox"
            checked={isAdult}
            onChange={(e) => setIsAdult(e.target.checked)}
            className="mt-0.5 h-4 w-4 accent-[rgb(var(--arcade-green))]"
          />
          <span className="text-xs">I am 18 years or older.</span>
        </label>

        <label className="flex items-start gap-2.5 cursor-pointer">
          <input
            type="checkbox"
            checked={understands}
            onChange={(e) => setUnderstands(e.target.checked)}
            className="mt-0.5 h-4 w-4 accent-[rgb(var(--arcade-green))]"
          />
          <span className="text-xs">
            I understand I am talking to a stranger and I will not share personal information.
          </span>
        </label>

        <div className="flex gap-2 pt-1">
          <RetroButton type="button" onClick={onClose} className="flex-1">
            CANCEL
          </RetroButton>
          <RetroButton
            type="button"
            variant="magenta"
            disabled={!ready}
            onClick={onConfirm}
            className="flex-1"
          >
            START MATCHING
          </RetroButton>
        </div>
      </div>
    </AccessibleModal>
  );
}
