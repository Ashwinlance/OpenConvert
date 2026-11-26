/** The universal workflow: add files → see detected formats → choose action/target → settings → convert →
 *  real progress → verified download. Every tool on the site is this one page driven by the registry. */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError, desktop, type Capability, type Config, type Job, type UploadedFile } from "../api";
import { JobCard } from "../components/JobCard";
import { defaults, SettingsForm } from "../components/SettingsForm";
import { availablePlans, errorText, findCapability, fmtLabel, humanDuration, humanSize } from "../logic";

type Item = { key: string; file: File; progress: number; state: "uploading" | "ready" | "error"; uploaded?: UploadedFile; error?: string };
let seq = 0;

export function ConvertPage({ caps, config }: { caps: Capability[]; config: Config | null }) {
  const [items, setItems] = useState<Item[]>([]);
  const [op, setOp] = useState<string | null>(null);
  const [target, setTarget] = useState<string | null>(null);
  const [values, setValues] = useState<Record<string, unknown>>({});
  const [jobs, setJobs] = useState<Record<string, Job>>({});
  const [order, setOrder] = useState<string[]>([]);
  const [startError, setStartError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const watchers = useRef<(() => void)[]>([]);
  useEffect(() => () => watchers.current.forEach((w) => w()), []);

  const ready = items.filter((i) => i.state === "ready" && i.uploaded).map((i) => i.uploaded!);
  const uploading = items.some((i) => i.state === "uploading");
  const plans = useMemo(() => availablePlans(caps, ready), [caps, ready.map((f) => f.id).join()]);
  const plan = plans.find((p) => p.op === op) ?? null;

  // Pick a sensible default action/target when the selection changes.
  useEffect(() => {
    if (!plans.length) { setOp(null); setTarget(null); return; }
    const p = plans.find((x) => x.op === op) ?? plans[0];
    setOp(p.op);
    if (!target || !p.targets.includes(target)) setTarget(p.targets.find((t) => t !== ready[0]?.format) ?? p.targets[0]);
  }, [plans]); // eslint-disable-line react-hooks/exhaustive-deps

  // Settings schema: one form when every file resolves to the same engine capability.
  const resolved = useMemo(() => {
    if (!plan || !target) return null;
    const t = target === "same" ? null : target;
    if (plan.together) {
      const r = findCapability(caps, plan.op, ready.map((f) => f.format ?? "bin"), t);
      return r ? { cap: r.cap, mixed: false } : null;
    }
    const found = ready.map((f) => findCapability(caps, plan.op, [f.format ?? "bin"], t));
    if (found.some((x) => !x)) return null;
    const engines = new Set(found.map((x) => x!.cap.engine + x!.cap.description));
    return { cap: found[0]!.cap, mixed: engines.size > 1 };
  }, [plan, target, caps, ready]);

  useEffect(() => { setValues(resolved && !resolved.mixed ? defaults(resolved.cap.options) : {}); }, [resolved?.cap, resolved?.mixed]);

  const addFiles = useCallback((list: FileList | File[]) => {
    const added = Array.from(list).map<Item>((file) => ({ key: `f${++seq}`, file, progress: 0, state: "uploading" }));
    setItems((cur) => [...cur, ...added]);
    for (const it of added) {
      if (config && it.file.size > config.max_upload_bytes) {
        update(it.key, { state: "error", error: errorText("input_too_large") });
        continue;
      }
      api.upload(it.file, (p) => update(it.key, { progress: p }))
        .then((u) => update(it.key, { state: "ready", uploaded: u, progress: 1 }))
        .catch((e: ApiError) => update(it.key, { state: "error", error: errorText(e.code, e.message) }));
    }
  }, [config]);

  function update(key: string, patch: Partial<Item>) {
    setItems((cur) => cur.map((i) => (i.key === key ? { ...i, ...patch } : i)));
  }

  function track(job: Job) {
    setJobs((j) => ({ ...j, [job.id]: job }));
    setOrder((o) => [job.id, ...o]);
    watchers.current.push(api.watch(job.id, (u) => setJobs((j) => ({ ...j, [u.id]: u }))));
  }

  async function start() {
    if (!plan || !target) return;
    setBusy(true);
    setStartError(null);
    const opts = resolved && !resolved.mixed
      ? Object.fromEntries(Object.entries(values).filter(([, v]) => v !== undefined && v !== ""))
      : {};
    const t = target === "same" ? null : target;
    try {
      if (plan.together) {
        track(await api.createJob(plan.op, ready.map((f) => f.id), t, opts));
        setItems([]);
      } else {
        const results = await Promise.allSettled(ready.map((f) => api.createJob(plan.op, [f.id], t, opts)));
        const errs: string[] = [];
        const started = new Set<string>();
        results.forEach((r, i) => {
          if (r.status === "fulfilled") { track(r.value); started.add(ready[i].id); }
          else errs.push(`${ready[i].name}: ${errorText((r.reason as ApiError).code, (r.reason as ApiError).message)}`);
        });
        // Keep only the files that could not start, so the user can adjust and retry them.
        setItems((cur) => cur.filter((i) => !i.uploaded || !started.has(i.uploaded.id)));
        if (errs.length) setStartError(errs.join("\n"));
      }
    } catch (e) {
      const err = e as ApiError;
      setStartError(errorText(err.code, err.message));
    } finally {
      setBusy(false);
    }
  }

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    if (e.dataTransfer.files.length) addFiles(e.dataTransfer.files);
  };

  const missingRequired = resolved && !resolved.mixed
    ? (resolved.cap.options.required ?? []).filter((k) => values[k] === undefined || values[k] === "")
    : [];

  return (
    <div className="space-y-6">
      <section aria-labelledby="step1" className="card p-5 sm:p-6">
        <h2 id="step1" className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">1 · Add files</h2>
        <div
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition
            ${dragging ? "border-accent bg-accent/10" : "border-line"}`}
          data-testid="dropzone">
          <p className="text-lg font-semibold">Drop files here</p>
          <p className="mt-1 text-sm text-muted">Images, audio, video, PDFs and archives — as many as you like.</p>
          <button type="button" className="btn-primary mt-4" onClick={() => input.current?.click()}>Choose files</button>
          <input ref={input} type="file" multiple className="sr-only" data-testid="file-input" aria-label="Choose files"
            onChange={(e) => { if (e.target.files) addFiles(e.target.files); e.target.value = ""; }} />
          {config && (
            <p className="mt-4 text-xs text-muted">
              {desktop()
                ? <>Processed on this computer · your original files are never changed · OpenConvert's working copies are cleared after {humanDuration(config.retention_s)} · works offline</>
                : <>Up to {humanSize(config.max_upload_bytes)} per file on this installation · files are deleted after {humanDuration(config.retention_s)} · no trackers</>}
            </p>
          )}
        </div>

        {items.length > 0 && (
          <ul className="mt-4 space-y-2" aria-label="Selected files">
            {items.map((it) => (
              <li key={it.key} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-raised px-3 py-2" data-testid="file-row">
                <span className="min-w-0 truncate text-sm">
                  <span className="font-medium">{it.file.name}</span>
                  <span className="text-muted"> · {humanSize(it.file.size)}</span>
                </span>
                <span className="flex items-center gap-2 text-sm">
                  {it.state === "uploading" && <span className="text-muted">Uploading {Math.round(it.progress * 100)}%</span>}
                  {it.state === "ready" && <FormatBadge file={it.uploaded!} original={it.file.name} />}
                  {it.state === "error" && <span className="text-danger" role="alert">{it.error}</span>}
                  <button className="rounded-lg px-2 text-muted hover:text-ink" aria-label={`Remove ${it.file.name}`}
                    onClick={() => setItems((c) => c.filter((x) => x.key !== it.key))}>✕</button>
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      {ready.length > 0 && (
        <section aria-labelledby="step2" className="card p-5 sm:p-6">
          <h2 id="step2" className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">2 · Choose what to do</h2>
          {plans.length === 0 ? (
            <p className="text-sm text-muted">No operation supports this combination of files. Try them separately.</p>
          ) : (
            <>
              <div role="radiogroup" aria-label="Action" className="flex flex-wrap gap-2">
                {plans.map((p) => (
                  <button key={p.op} role="radio" aria-checked={p.op === op} className={`chip ${p.op === op ? "chip-on" : ""}`}
                    onClick={() => { setOp(p.op); setTarget(p.targets[0]); }}>
                    {p.label}{p.together ? ` (${ready.length} files)` : ""}
                  </button>
                ))}
              </div>
              {plan && plan.targets.length > 1 && (
                <div className="mt-5">
                  <p className="label" id="target-label">Output format</p>
                  <div role="radiogroup" aria-labelledby="target-label" className="flex flex-wrap gap-2">
                    {plan.targets.map((t) => (
                      <button key={t} role="radio" aria-checked={t === target} className={`chip ${t === target ? "chip-on" : ""}`}
                        onClick={() => setTarget(t)}>{t === "same" ? "Keep format" : fmtLabel(t)}</button>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </section>
      )}

      {plan && resolved && (
        <section aria-labelledby="step3" className="card p-5 sm:p-6">
          <h2 id="step3" className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">3 · Settings</h2>
          {resolved.mixed
            ? <p className="text-sm text-muted">These files use different engines, so each will use its default settings.</p>
            : <SettingsForm schema={resolved.cap.options} values={values} onChange={setValues} />}
          {startError && <pre className="mt-4 whitespace-pre-wrap text-sm text-danger" role="alert">{startError}</pre>}
          <div className="mt-6 flex flex-wrap items-center gap-3">
            <button className="btn-primary px-6 py-3 text-base" disabled={busy || uploading || missingRequired.length > 0}
              onClick={start} data-testid="start">
              {busy ? "Starting…" : plan.together ? `${plan.label}` : `Start ${ready.length > 1 ? `${ready.length} conversions` : ""}`.trim()}
            </button>
            {missingRequired.length > 0 && <span className="text-sm text-muted">Fill in: {missingRequired.join(", ")}</span>}
            {uploading && <span className="text-sm text-muted">Waiting for uploads to finish…</span>}
          </div>
        </section>
      )}

      {order.length > 0 && (
        <section aria-labelledby="step4">
          <h2 id="step4" className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted">4 · Results</h2>
          <ul className="space-y-3">{order.map((id) => <JobCard key={id} job={jobs[id]} />)}</ul>
        </section>
      )}
    </div>
  );
}

function FormatBadge({ file, original }: { file: UploadedFile; original: string }) {
  const ext = original.split(".").pop()?.toLowerCase();
  const fmt = file.format;
  const mismatch = fmt && ext && ext !== fmt && !(fmt === "jpg" && ext === "jpeg") && !(fmt === "tiff" && ext === "tif");
  return (
    <span className="flex items-center gap-2">
      <span className="rounded-md bg-accent/15 px-2 py-0.5 text-xs font-semibold text-accent" data-testid="detected">
        {fmt ? (file.label ?? fmtLabel(fmt)) : "Unknown type"}
      </span>
      {mismatch && <span className="text-xs text-muted" title="Detected from the file's contents, not its name">actually {fmtLabel(fmt!)}</span>}
    </span>
  );
}
