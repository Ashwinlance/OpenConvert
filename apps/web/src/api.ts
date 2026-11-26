/** Typed client for the OpenConvert REST API (same API in web, self-host and desktop modes). */

export type OptionSpec = {
  type?: "integer" | "number" | "string" | "boolean";
  enum?: (string | number | boolean | null)[];
  minimum?: number;
  maximum?: number;
  pattern?: string;
  default?: unknown;
  description?: string;
};
export type Schema = { properties: Record<string, OptionSpec>; required?: string[] };

export type Capability = {
  engine: string;
  operation: string;
  inputs: string[];
  outputs: string[];
  options: Schema;
  description: string;
  multi_input: boolean;
  min_inputs: number;
};

export type UploadedFile = {
  id: string;
  name: string;
  size: number;
  format: string | null;
  label: string | null;
  kind: string | null;
  expires_at: number;
  operations?: Record<string, string[]>;
};

export type JobStatus =
  | "queued" | "ingesting" | "validating" | "running" | "verifying"
  | "completed" | "rejected" | "failed" | "cancelled" | "expired";

export type OutputFile = UploadedFile & { observed: Record<string, unknown>; download_url: string };

export type Job = {
  id: string;
  status: JobStatus;
  operation: string;
  target: string | null;
  options: Record<string, unknown>;
  progress: number;
  engine: string | null;
  engine_version: string | null;
  error_code: string | null;
  error: string | null;
  created_at: number;
  finished_at: number | null;
  expires_at: number;
  inputs: (UploadedFile & { expired?: boolean })[];
  outputs: OutputFile[];
};

export type Engine = { id: string; available: boolean; version: string; licence: string; reason: string };
export type Config = { retention_s: number; download_ttl_s: number; max_upload_bytes: number; workers: number; auth: string };

export const TERMINAL: JobStatus[] = ["completed", "rejected", "failed", "cancelled", "expired"];

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

const CSRF = { "X-OpenConvert-Request": "1" };

/** Desktop app: the Tauri shell injects a per-launch token before the page loads. */
declare global {
  interface Window { __OPENCONVERT__?: { token: string; desktop: boolean } }
}
export const desktop = (): boolean => Boolean(window.__OPENCONVERT__?.desktop);
function authHeaders(): Record<string, string> {
  const t = window.__OPENCONVERT__?.token;
  return t ? { ...CSRF, Authorization: `Bearer ${t}` } : CSRF;
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(path, { credentials: "same-origin", ...init, headers: { ...authHeaders(), ...(init.headers ?? {}) } });
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = Array.isArray(body.detail) ? body.detail.map((d: { msg: string }) => d.msg).join("; ") : undefined;
    throw new ApiError(res.status, body.error_code ?? "http_" + res.status, body.message ?? detail ?? res.statusText);
  }
  return body as T;
}

export const api = {
  config: () => call<Config>("/api/v1/config"),
  engines: () => call<Engine[]>("/api/v1/engines"),
  capabilities: () => call<Capability[]>("/api/v1/capabilities"),
  jobs: () => call<Job[]>("/api/v1/jobs"),
  job: (id: string) => call<Job>(`/api/v1/jobs/${id}`),
  createJob: (operation: string, fileIds: string[], target: string | null, options: Record<string, unknown>) =>
    call<Job>("/api/v1/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ operation, file_ids: fileIds, target, options }),
    }),
  cancel: (id: string) => call<Job>(`/api/v1/jobs/${id}/cancel`, { method: "POST" }),
  deleteJob: (id: string) => call<void>(`/api/v1/jobs/${id}`, { method: "DELETE" }),

  /** Raw-body upload with real byte progress (XHR, because fetch has no upload progress events). */
  upload(file: File, onProgress: (fraction: number) => void): Promise<UploadedFile> {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", "/api/v1/files");
      for (const [k, v] of Object.entries(authHeaders())) xhr.setRequestHeader(k, v);
      xhr.setRequestHeader("X-Filename", encodeURIComponent(file.name));
      xhr.setRequestHeader("Content-Type", "application/octet-stream");
      xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
      xhr.onload = () => {
        let body: Record<string, string> = {};
        try { body = JSON.parse(xhr.responseText); } catch { /* non-JSON error */ }
        if (xhr.status >= 200 && xhr.status < 300) resolve(body as unknown as UploadedFile);
        else reject(new ApiError(xhr.status, body.error_code ?? "http_" + xhr.status, body.message ?? xhr.statusText));
      };
      xhr.onerror = () => reject(new ApiError(0, "network", "Network error while uploading"));
      xhr.send(file);
    });
  },

  /** Server-sent events with automatic fallback to polling if the stream drops. */
  watch(id: string, onUpdate: (job: Job) => void): () => void {
    let closed = false;
    // EventSource cannot send an Authorization header, so token mode (desktop) polls instead.
    let es: EventSource | null = window.__OPENCONVERT__?.token ? null : new EventSource(`/api/v1/jobs/${id}/events`);
    let timer: number | undefined;
    const poll = async () => {
      if (closed) return;
      try {
        const j = await api.job(id);
        onUpdate(j);
        if (TERMINAL.includes(j.status)) return;
      } catch { /* retry */ }
      timer = window.setTimeout(poll, 1000);
    };
    if (!es) { poll(); return () => { closed = true; if (timer) clearTimeout(timer); }; }
    es.addEventListener("job", (e) => {
      const j = JSON.parse((e as MessageEvent).data) as Job;
      onUpdate(j);
      if (TERMINAL.includes(j.status)) { es?.close(); es = null; }
    });
    es.onerror = () => { es?.close(); es = null; if (!closed) poll(); };
    return () => { closed = true; es?.close(); if (timer) clearTimeout(timer); };
  },
};
