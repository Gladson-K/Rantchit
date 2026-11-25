import { API_BASE } from './api';

export interface LinkAssessment {
  label: 'low' | 'medium' | 'high' | 'not_scanned' | string;
  score: number;
  engine: string;
  version: string;
  reasons: string[];
  disclosure: string;
}

export interface CreatedLink {
  code: string;
  short_url: string;
  target_url: string;
  expires_at: string;
  status: string;
  fragment_removed: boolean;
  manage_token: string;
  ai: LinkAssessment;
}

export interface LinkInfo {
  code: string;
  target_url: string;
  status: string;
  created_at: string;
  expires_at: string;
  revoked_at: string | null;
  click_count: number;
  fragment_removed: boolean;
  ai: LinkAssessment;
}

export interface StoredLink {
  code: string;
  token: string;
  shortUrl: string;
  targetUrl: string;
  expiresAt: string;
}

export function stripFragment(rawUrl: string): { url: string; fragmentRemoved: boolean } {
  const parsed = new URL(rawUrl.trim());
  const fragmentRemoved = parsed.hash.length > 0;
  parsed.hash = '';
  return { url: parsed.toString(), fragmentRemoved };
}

async function handle<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: `Request failed (${response.status})` }));
    throw new Error(body.detail || `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export async function createShortLink(url: string, expiresInMinutes: number): Promise<CreatedLink> {
  const response = await fetch(`${API_BASE}/api/v1/links`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, expires_in_minutes: expiresInMinutes }),
  });
  return handle<CreatedLink>(response);
}

export async function getShortLinkInfo(code: string): Promise<LinkInfo> {
  const response = await fetch(`${API_BASE}/api/v1/links/${encodeURIComponent(code)}`, {
    headers: { 'Content-Type': 'application/json' },
  });
  return handle<LinkInfo>(response);
}

export async function revokeShortLink(code: string, token: string, hardDelete = false): Promise<void> {
  const response = await fetch(`${API_BASE}/api/v1/links/${encodeURIComponent(code)}`, {
    method: 'DELETE',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ manage_token: token, hard_delete: hardDelete }),
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: `Revoke failed (${response.status})` }));
    throw new Error(body.detail || `Revoke failed (${response.status})`);
  }
}
