import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Marquee, RetroButton, RetroWindow, ThemeToggle } from '../components/RetroUI';
import {
  createShortLink,
  CreatedLink,
  revokeShortLink,
  StoredLink,
  stripFragment,
} from '../lib/links';

const STORAGE_KEY = 'rantchit_secure_links';

function loadLinks(): StoredLink[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    const now = Date.now();
    const active = (parsed as StoredLink[]).filter((entry) => Date.parse(entry.expiresAt) > now);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(active));
    return active;
  } catch {
    return [];
  }
}

function saveLinks(links: StoredLink[]): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(links));
  } catch {
    return;
  }
}

export function LinksScreen() {
  const navigate = useNavigate();
  const [urlInput, setUrlInput] = useState('');
  const [expiresIn, setExpiresIn] = useState(1440);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<CreatedLink | null>(null);
  const [links, setLinks] = useState<StoredLink[]>(loadLinks);

  const create = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setCreated(null);
    try {
      const prepared = stripFragment(urlInput);
      const result = await createShortLink(prepared.url, expiresIn);
      setCreated(result);
      const next = [
        {
          code: result.code,
          token: result.manage_token,
          shortUrl: result.short_url,
          targetUrl: result.target_url,
          expiresAt: result.expires_at,
        },
        ...links,
      ].slice(0, 50);
      setLinks(next);
      saveLinks(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create link');
    } finally {
      setBusy(false);
    }
  };

  const revoke = async (entry: StoredLink, hardDelete = false) => {
    setBusy(true);
    setError(null);
    try {
      await revokeShortLink(entry.code, entry.token, hardDelete);
      const next = links.filter((item) => item.code !== entry.code);
      setLinks(next);
      saveLinks(next);
      if (created?.code === entry.code) setCreated(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not revoke link');
    } finally {
      setBusy(false);
    }
  };

  const copy = async (value: string) => {
    try {
      await navigator.clipboard.writeText(value);
    } catch {
      setError('Clipboard unavailable; select and copy manually.');
    }
  };

  return (
    <div className="min-h-screen bg-arcade-bg text-arcade-text flex flex-col">
      <header className="border-b-3 border-arcade-border bg-arcade-deep px-4 py-3">
        <div className="max-w-5xl mx-auto flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="font-pixel text-[14px] neon-green">RANTCHIT</span>
            <span className="font-pixel text-[7px] px-1.5 py-0.5 border-2 border-arcade-cyan text-arcade-cyan">
              SECURE LINKS
            </span>
          </div>
          <div className="flex items-center gap-2">
            <RetroButton type="button" onClick={() => navigate('/')} data-testid="links-home">
              HOME
            </RetroButton>
            <ThemeToggle compact />
          </div>
        </div>
      </header>

      <Marquee items={['SHORT LINKS', 'LOCAL AI SCAN', 'HUMAN CHECK', 'NO TRACKING', 'REVOKE ANYTIME']} />

      <main className="max-w-5xl mx-auto w-full px-4 py-8 space-y-5 flex-1">
        <div className="text-center space-y-2">
          <h1 className="font-pixel text-xl text-arcade-green neon-green">SHORTEN. CHECK. SHARE.</h1>
          <p className="font-term text-base text-arcade-muted">
            Links are scanned locally. The URL fragment is removed before the server sees the link,
            so room secrets never leave the browser.
          </p>
        </div>

        <RetroWindow title="Create Secure Link" tone="light" testId="link-create-window">
          <form onSubmit={create} className="space-y-4">
            <div>
              <label className="block retro-label mb-1.5" htmlFor="link-url">
                Destination URL
              </label>
              <input
                id="link-url"
                type="url"
                value={urlInput}
                onChange={(event) => setUrlInput(event.target.value)}
                placeholder="https://example.com/page"
                className="retro-input w-full"
                data-testid="link-url-input"
                required
              />
              <p className="mt-1.5 font-term text-xs text-arcade-muted">
                HTTPS only. Local addresses, credentials, non-standard ports, and sensitive
                query keys are rejected. Fragments are removed before scanning.
              </p>
            </div>

            <div className="flex flex-col sm:flex-row gap-3 sm:items-end">
              <div className="flex-1">
                <label className="block retro-label mb-1.5" htmlFor="link-ttl">
                  Expires after
                </label>
                <select
                  id="link-ttl"
                  value={expiresIn}
                  onChange={(event) => setExpiresIn(Number(event.target.value))}
                  className="retro-input w-full"
                  data-testid="link-ttl-select"
                >
                  <option value={60}>1 hour</option>
                  <option value={1440}>24 hours</option>
                  <option value={10080}>7 days</option>
                </select>
              </div>
              <RetroButton
                type="submit"
                variant="green"
                disabled={busy || !urlInput.trim()}
                className="sm:w-56 !py-3"
                data-testid="link-create-btn"
              >
                {busy ? 'WORKING...' : 'SHORTEN + SCAN'}
              </RetroButton>
            </div>

            {error && (
              <div className="border-2 border-arcade-red text-arcade-red p-2.5 font-term text-sm" data-testid="link-error">
                {error}
              </div>
            )}
          </form>
        </RetroWindow>

        {created && (
          <RetroWindow title="Link Ready" tone="dark" testId="link-result-window">
            <div className="space-y-3">
              <div
                className={`inline-block px-2 py-1 border-2 font-pixel text-[9px] uppercase ${
                  created.ai.label === 'high'
                    ? 'border-arcade-red text-arcade-red'
                    : created.ai.label === 'medium'
                      ? 'border-arcade-yellow text-arcade-yellow'
                      : 'border-arcade-green text-arcade-green'
                }`}
                data-testid="link-ai-label"
              >
                AI RISK: {created.ai.label} ({created.ai.score}/100)
              </div>
              <ul className="list-disc pl-5 font-term text-sm text-arcade-text" data-testid="link-ai-reasons">
                {created.ai.reasons.map((reason) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
              <p className="font-term text-xs text-arcade-muted" data-testid="link-ai-disclosure">
                {created.ai.disclosure} The score is automated and advisory; you decide
                whether to continue. Medium/high links are paused for your confirmation.
              </p>

              <div>
                <label className="block retro-label mb-1.5" htmlFor="short-url">
                  Short URL
                </label>
                <div className="flex gap-2">
                  <input
                    id="short-url"
                    readOnly
                    value={created.short_url}
                    className="retro-input flex-1"
                    data-testid="link-short-url"
                    onFocus={(event) => event.currentTarget.select()}
                  />
                  <RetroButton type="button" onClick={() => copy(created.short_url)} data-testid="link-copy-btn">
                    COPY
                  </RetroButton>
                  <RetroButton
                    type="button"
                    variant="cyan"
                    onClick={() => window.location.assign(created.short_url)}
                    data-testid="link-open-btn"
                  >
                    OPEN
                  </RetroButton>
                </div>
              </div>
              <p className="font-term text-xs text-arcade-muted">
                Management token saved in this browser. {created.fragment_removed
                  ? 'Fragment removed before scanning and storage.'
                  : 'No fragment detected.'}
              </p>
            </div>
          </RetroWindow>
        )}

        <RetroWindow title="Your Links" tone="dark" testId="link-list-window">
          {links.length === 0 ? (
            <p className="font-term text-sm text-arcade-muted">No links stored in this browser yet.</p>
          ) : (
            <div className="space-y-2" data-testid="link-list">
              {links.map((entry) => (
                <div
                  key={entry.code}
                  className="flex flex-col sm:flex-row sm:items-center gap-2 border border-arcade-border p-2"
                >
                  <div className="flex-1 min-w-0">
                    <div className="font-pixel text-[9px] text-arcade-cyan truncate">{entry.shortUrl}</div>
                    <div className="font-term text-xs text-arcade-muted truncate">{entry.targetUrl}</div>
                  </div>
                  <div className="flex gap-2 shrink-0">
                    <RetroButton
                      type="button"
                      variant="cyan"
                      onClick={() => window.location.assign(entry.shortUrl)}
                      data-testid={`link-list-open-${entry.code}`}
                    >
                      OPEN
                    </RetroButton>
                    <RetroButton
                      type="button"
                      variant="red"
                      disabled={busy}
                      onClick={() => revoke(entry)}
                      data-testid={`link-list-revoke-${entry.code}`}
                    >
                      REVOKE
                    </RetroButton>
                    <RetroButton
                      type="button"
                      variant="red"
                      disabled={busy}
                      onClick={() => revoke(entry, true)}
                      data-testid={`link-list-delete-${entry.code}`}
                    >
                      DELETE
                    </RetroButton>
                  </div>
                </div>
              ))}
            </div>
          )}
        </RetroWindow>

        <p className="text-center font-term text-xs text-arcade-muted">
          This service is not a guarantee of safety. AI output is advisory and must be checked by a human.
        </p>
      </main>
    </div>
  );
}
