import { MatchResult, MatchState } from './types';

/**
 * Client side of anonymous Quick Match.
 *
 * The server pairs two sockets and returns a throwaway room id, two one-time
 * join tokens, a per-side report token, and a shared `session_secret` used only
 * as the XBF-MKC KDF salt. The real AES key still comes from in-room ECDH.
 */

export interface MatchQueueInfo {
  position?: number;
  elapsed?: number;
}

function wsBase(): string {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return (
    (import.meta.env.VITE_WS_BASE_URL as string | undefined) ||
    (typeof localStorage !== 'undefined' ? localStorage.getItem('rantchit_ws_base') : null) ||
    `${protocol}//${window.location.host}`
  );
}

export interface MatchHandle {
  promise: Promise<MatchResult>;
  cancel: () => void;
}

export function findMatch(
  onState: (state: MatchState, info?: MatchQueueInfo) => void,
): MatchHandle {
  let socket: WebSocket | null = null;
  let settled = false;
  let cancelled = false;
  const startedAt = Date.now();

  const promise = new Promise<MatchResult>((resolve, reject) => {
    const fail = (message: string) => {
      if (settled) return;
      settled = true;
      try {
        socket?.close(1000, 'match-failed');
      } catch {
        /* ignore */
      }
      onState('error');
      reject(new Error(message));
    };

    try {
      socket = new WebSocket(`${wsBase()}/ws/match`);
    } catch {
      fail('Could not open the matchmaking channel.');
      return;
    }

    socket.onopen = () => onState('queued', { elapsed: 0 });

    socket.onmessage = (event) => {
      let data: any;
      try {
        data = JSON.parse(event.data);
      } catch {
        return;
      }

      switch (data.type) {
        case 'queued':
          onState('queued', {
            position: typeof data.position === 'number' ? data.position : undefined,
            elapsed: Math.round((Date.now() - startedAt) / 1000),
          });
          break;
        case 'matched':
          if (settled) return;
          settled = true;
          onState('matched');
          try {
            socket?.close(1000, 'matched');
          } catch {
            /* ignore */
          }
          resolve({
            roomId: data.room_id,
            token: data.token,
            reportToken: data.report_token,
            sessionSecret: data.session_secret,
            role: data.role === 'host' ? 'host' : 'guest',
            expiresAt: data.expires_at,
          });
          break;
        case 'timeout':
          settled = true;
          onState('timeout');
          reject(new Error('No one is around right now. Try again in a moment.'));
          break;
        case 'error':
          fail('Matchmaking is unavailable right now.');
          break;
        default:
          break;
      }
    };

    socket.onerror = () => fail('Could not reach the matchmaking server.');
    socket.onclose = () => {
      if (settled || cancelled) return;
      settled = true;
      onState('error');
      reject(new Error('The matchmaking connection closed before a match was found.'));
    };
  });

  const cancel = () => {
    if (settled) return;
    cancelled = true;
    settled = true;
    try {
      socket?.close(1000, 'cancelled');
    } catch {
      /* ignore */
    }
    onState('idle');
  };

  return { promise, cancel };
}
