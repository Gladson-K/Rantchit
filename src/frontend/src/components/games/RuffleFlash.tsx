import React, { useEffect, useRef, useState } from 'react';
import { RetroButton } from '../RetroUI';
import {
  EXTERNAL_GAME_HOSTS,
  MAX_SWF_BYTES,
  RUFFLE_URL,
  RUFFLE_VERSION,
} from '../../lib/constants';
import { FlashCatalog, FlashCatalogGame, isAllowedFlashUrl, loadFlashCatalog } from '../../lib/flashCatalog';
import { GameMeta } from '../../lib/types';

declare global {
  interface Window {
    RufflePlayer?: any;
    __ruffleLoading?: Promise<any>;
  }
}

const RUFFLE_BASE = RUFFLE_URL.replace(/ruffle\.js$/, '');

interface RuffleFlashProps {
  meta: GameMeta;
}

interface FlashSource {
  url: string;
  label: string;
  kind: 'catalog' | 'url' | 'file';
  game?: FlashCatalogGame;
}

function validateSwf(raw: string): { ok: boolean; reason?: string } {
  if (!raw.trim()) return { ok: false, reason: 'Enter a .swf URL to load.' };
  if (!isAllowedFlashUrl(raw)) {
    return {
      ok: false,
      reason: `Use a /games/ path or an allow-listed https host (${EXTERNAL_GAME_HOSTS.join(', ')}).`,
    };
  }
  return { ok: true };
}

function loadRuffle(): Promise<any> {
  if (window.RufflePlayer?.newest) return Promise.resolve(window.RufflePlayer);
  if (window.__ruffleLoading) return window.__ruffleLoading;

  window.__ruffleLoading = new Promise((resolve, reject) => {
    const finish = () => {
      if (window.RufflePlayer?.newest) resolve(window.RufflePlayer);
      else reject(new Error('Ruffle loaded but did not initialise.'));
    };
    const fail = () => {
      window.__ruffleLoading = undefined;
      document.querySelector<HTMLScriptElement>('script[data-ruffle]')?.remove();
      reject(new Error(`Could not load ${RUFFLE_URL}. Is Ruffle installed in public/ruffle/?`));
    };

    const existing = document.querySelector<HTMLScriptElement>('script[data-ruffle]');
    if (existing) {
      existing.addEventListener('load', finish);
      existing.addEventListener('error', fail);
      if (window.RufflePlayer?.newest) finish();
      return;
    }
    const script = document.createElement('script');
    script.src = RUFFLE_URL;
    script.dataset.ruffle = 'true';
    script.addEventListener('load', finish);
    script.addEventListener('error', fail);
    document.head.appendChild(script);
  });
  return window.__ruffleLoading;
}

/**
 * Plays a `.swf` using the self-hosted Ruffle WASM runtime.
 *
 * Ruffle is vendored under `/ruffle/` (never a third-party CDN), so it satisfies
 * the strict `script-src 'self'` CSP. Games come from the curated, open-licensed
 * catalog, an allow-listed https URL, or a local file that is decoded from a
 * `blob:` URL and never uploaded anywhere.
 */
export function RuffleFlash({ meta }: RuffleFlashProps) {
  const [catalog, setCatalog] = useState<FlashCatalog | null>(null);
  const [input, setInput] = useState(meta.url ?? '');
  const [source, setSource] = useState<FlashSource | null>(null);
  const [status, setStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle');
  const [error, setError] = useState<string | null>(null);
  const hostRef = useRef<HTMLDivElement>(null);
  const blobUrlRef = useRef<string | null>(null);

  useEffect(() => {
    let alive = true;
    loadFlashCatalog().then((next) => {
      if (alive) setCatalog(next);
    });
    return () => {
      alive = false;
    };
  }, []);

  useEffect(
    () => () => {
      if (blobUrlRef.current) URL.revokeObjectURL(blobUrlRef.current);
      blobUrlRef.current = null;
    },
    []
  );

  const revokeBlob = () => {
    if (blobUrlRef.current) URL.revokeObjectURL(blobUrlRef.current);
    blobUrlRef.current = null;
  };

  const boot = (next: FlashSource) => {
    setError(null);
    setStatus('loading');
    setSource(next);
  };

  const loadUrl = () => {
    const result = validateSwf(input);
    if (!result.ok) {
      setError(result.reason ?? 'Invalid .swf URL.');
      return;
    }
    revokeBlob();
    boot({ url: input.trim(), label: input.trim(), kind: 'url' });
  };

  const loadCatalogGame = (game: FlashCatalogGame) => {
    revokeBlob();
    boot({ url: game.url, label: game.title, kind: 'catalog', game });
  };

  const loadFile = (file?: File) => {
    if (!file) return;
    if (!/\.(swf|spl)$/i.test(file.name)) {
      setError('Only .swf (or .spl) files can be opened.');
      return;
    }
    if (file.size > MAX_SWF_BYTES) {
      setError(`That file is too large (max ${Math.round(MAX_SWF_BYTES / (1024 * 1024))} MB).`);
      return;
    }
    revokeBlob();
    const url = URL.createObjectURL(file);
    blobUrlRef.current = url;
    boot({ url, label: file.name, kind: 'file' });
  };

  useEffect(() => {
    if (!source) return;
    let cancelled = false;
    const host = hostRef.current;
    if (!host) return;

    loadRuffle()
      .then((ruffle) => {
        if (cancelled) return;
        const player = ruffle.newest().createPlayer();
        player.style.width = '100%';
        player.style.height = '480px';
        host.replaceChildren(player);
        return player.ruffle().load({ url: source.url, base: RUFFLE_BASE });
      })
      .then(() => {
        if (!cancelled) setStatus('ready');
      })
      .catch((e: Error) => {
        if (cancelled) return;
        setError(e.message || 'Could not start Ruffle.');
        setStatus('error');
      });

    return () => {
      cancelled = true;
      host.replaceChildren();
    };
  }, [source]);

  const statusText =
    status === 'loading'
      ? 'Booting Ruffle runtime...'
      : status === 'error'
        ? 'Runtime failed'
        : status === 'ready'
          ? ''
          : 'Pick a game, paste a URL, or open a local .swf';

  return (
    <div className="space-y-3">
      <div className="retro-inset border-2 border-arcade-amber/60 p-3 space-y-1">
        <p className="font-term text-base text-arcade-amber leading-snug">
          Flash is end-of-life; this plays `.swf` files through self-hosted Ruffle {RUFFLE_VERSION}
          (WASM), never a third-party CDN. A loaded `.swf` is guest code — only run files you trust.
        </p>
        <p className="font-term text-sm text-arcade-muted leading-snug">
          Local files are decoded from a browser `blob:` URL and are <strong>never uploaded</strong>.
        </p>
      </div>

      <div className="retro-panel p-3 space-y-2">
        <div className="flex items-center justify-between">
          <span className="retro-label">Curated vault</span>
          <span className="font-pixel text-[7px] text-arcade-muted">
            {catalog ? `${catalog.games.length} OPEN-LICENSED` : 'LOADING...'}
          </span>
        </div>
        {catalog && catalog.games.length > 0 ? (
          <div data-testid="flash-catalog" className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {catalog.games.map((game) => (
              <div key={game.id} className="retro-inset border-2 border-arcade-border p-2 space-y-1">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-pixel text-[9px] text-arcade-text">{game.title}</div>
                    <div className="font-term text-sm text-arcade-muted leading-tight">
                      {game.author} · {game.players || 'GAME'}
                    </div>
                  </div>
                  <RetroButton
                    variant="red"
                    className="!px-2.5 !py-1 !text-[8px]"
                    data-testid={`flash-game-${game.id}`}
                    onClick={() => loadCatalogGame(game)}
                  >
                    BOOT
                  </RetroButton>
                </div>
                {game.description && (
                  <p className="font-term text-sm text-arcade-muted leading-snug">{game.description}</p>
                )}
                <div className="font-pixel text-[7px] text-arcade-cyan">
                  {game.license}
                  {game.creditUrl ? (
                    <>
                      {' · '}
                      <a
                        className="underline hover:text-arcade-green"
                        href={game.creditUrl}
                        target="_blank"
                        rel="noreferrer noopener"
                      >
                        CREDIT
                      </a>
                    </>
                  ) : null}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="font-term text-base text-arcade-muted">
            {catalog ? 'No curated games yet — add entries to public/games/catalog.json.' : 'Loading catalog...'}
          </p>
        )}
      </div>

      <div className="retro-panel p-3 space-y-2">
        <span className="retro-label">Open local .swf</span>
        <label className="flex flex-col sm:flex-row gap-2 items-start sm:items-center">
          <input
            type="file"
            accept=".swf,.spl"
            data-testid="swf-file-input"
            onChange={(e) => {
              loadFile(e.target.files?.[0]);
              e.target.value = '';
            }}
            className="retro-input flex-1 file:mr-3 file:border-0 file:bg-arcade-deep file:font-pixel file:text-[8px] file:text-arcade-cyan file:px-2 file:py-1"
          />
        </label>
        <p className="font-term text-sm text-arcade-muted">
          Max {Math.round(MAX_SWF_BYTES / (1024 * 1024))} MB. The file stays in this tab.
        </p>
      </div>

      <div className="retro-panel p-3 space-y-2">
        <span className="retro-label">.SWF URL</span>
        <div className="flex flex-col sm:flex-row gap-2">
          <input
            className="retro-input flex-1"
            placeholder="/games/your-game.swf"
            data-testid="swf-url-input"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && loadUrl()}
          />
          <RetroButton variant="red" data-testid="swf-boot" onClick={loadUrl}>
            BOOT
          </RetroButton>
        </div>
        <p className="font-term text-sm text-arcade-muted">
          Bundle `.swf` files in <code>public/games/</code> or use an allow-listed https host.
        </p>
      </div>

      {(error || source) && (
        <div className="retro-inset border-2 border-arcade-border p-2 space-y-1">
          {source && (
            <div className="font-pixel text-[8px] text-arcade-cyan break-all">
              {source.label}
              {source.game ? ` · ${source.game.license}` : source.kind === 'file' ? ' · LOCAL FILE (NEVER UPLOADED)' : ''}
            </div>
          )}
          {error && (
            <p className="font-term text-base text-arcade-red" data-testid="ruffle-error">
              {error}
            </p>
          )}
        </div>
      )}

      <div className="relative w-full border-2 border-arcade-border bg-black">
        <div ref={hostRef} data-testid="ruffle-host" className="w-full h-[480px]" />
        {status !== 'ready' && (
          <div className="absolute inset-0 flex items-center justify-center p-4">
            <span
              className={`font-term text-base ${status === 'error' ? 'text-arcade-red' : 'text-arcade-muted'}`}
              data-testid="ruffle-status"
            >
              {statusText}
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
