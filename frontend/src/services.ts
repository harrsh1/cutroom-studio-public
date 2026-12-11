export type Account = {
  id: string;
  username: string;
  status: string;
  paused: boolean;
  auto_allowed: boolean;
  queue_only: boolean;
  niche: string;
};
export type Studio = {
  username: string;
  accounts: Account[];
  timezone: string;
  interval: number;
  buffer: number;
  environment: string;
  voice_preview: boolean;
  integrations: Record<string, string | boolean>;
};
export type Job = {
  id: string;
  title: string;
  state: string;
  slot: string;
  revision: number;
  error: string | null;
  has_video: boolean;
  can_reschedule: boolean;
};
export type Entry = {
  id: string;
  job_id: string | null;
  created_at: string;
  version?: number;
  payload: Record<string, unknown>;
};
export type Stats = {
  queued: number;
  generated: number;
  published: number;
  qa_rate: number | null;
  failed: number;
  approved: number;
  autonomous: boolean;
  next_slot: string | null;
  recent_performance: { metrics: Record<string, number> } | null;
};
export type Detail = Job & {
  can_reschedule: boolean;
  brief: Record<string, unknown> | null;
  metadata: { caption: string; hashtags: string[] } | null;
  checks:
    | {
        stage: number;
        name: string;
        status: string;
        evidence: string;
        correction: string;
      }[]
    | null;
  preview: string | null;
  qa_digest: string;
  approved_digest: string | null;
  timeline: Record<string, unknown> | null;
};
export class StudioError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const form = body instanceof FormData;
  const r = await fetch("/api" + path, {
    method: body === undefined ? "GET" : "POST",
    credentials: "same-origin",
    headers: {
      "x-studio-request": "1",
      ...(!form && body !== undefined
        ? { "Content-Type": "application/json" }
        : {}),
    },
    body: body === undefined ? undefined : form ? body : JSON.stringify(body),
  });
  if (!r.ok) {
    const v = await r.json().catch(() => ({}));
    throw new StudioError(
      r.status,
      typeof v.detail === "string" ? v.detail : `Request failed (${r.status})`,
    );
  }
  return r.json();
}
export function date(s: string, zone: string) {
  return new Intl.DateTimeFormat(undefined, {
    timeZone: zone,
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(s));
}
