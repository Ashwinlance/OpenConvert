import type { Job } from "../api";
import { api, TERMINAL } from "../api";
import { errorText, fmtLabel, humanSize, OP_LABELS, STATUS_TEXT } from "../logic";

export function JobCard({ job, onRemove }: { job: Job; onRemove?: () => void }) {
  const done = TERMINAL.includes(job.status);
  const pct = Math.round(job.progress * 100);
  const names = job.inputs.map((i) => i.name ?? "expired file").join(", ");
  const tone = job.status === "completed" ? "text-ok" : ["failed", "rejected"].includes(job.status) ? "text-danger" : "text-muted";
  const indeterminate = !done && (job.status === "queued" || job.progress === 0);

  return (
    <li className="card p-4" data-testid="job" data-status={job.status}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate font-semibold" title={names}>{names}</p>
          <p className="text-sm text-muted">
            {OP_LABELS[job.operation] ?? job.operation}
            {job.target && job.operation === "convert" ? ` → ${fmtLabel(job.target)}` : ""}
            {job.engine ? ` · ${job.engine}${job.engine_version ? " " + job.engine_version.split("-")[0] : ""}` : ""}
          </p>
        </div>
        <span className={`text-sm font-semibold ${tone}`} aria-live="polite">
          {STATUS_TEXT[job.status]}{!done && job.status !== "queued" ? ` · ${pct}%` : ""}
        </span>
      </div>

      {!done && (
        <div className="mt-3 h-2 overflow-hidden rounded-full bg-raised" role="progressbar" aria-label="Conversion progress"
          aria-valuemin={0} aria-valuemax={100} aria-valuenow={indeterminate ? undefined : pct}>
          <div className={`h-full rounded-full bg-gradient-to-r from-teal to-electric transition-[width] duration-300 ${indeterminate ? "w-1/4 animate-pulse" : ""}`}
            style={indeterminate ? undefined : { width: `${pct}%` }} />
        </div>
      )}

      {["failed", "rejected"].includes(job.status) && (
        <p className="mt-2 text-sm text-danger" role="alert">{errorText(job.error_code, job.error)}</p>
      )}

      {job.outputs.length > 0 && (
        <ul className="mt-3 space-y-2">
          {job.outputs.map((o) => (
            <li key={o.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-raised px-3 py-2">
              <span className="min-w-0 truncate text-sm">
                <span className="font-medium">{o.name}</span>
                <span className="text-muted"> · {humanSize(o.size)}{verifiedText(o.observed)}</span>
              </span>
              <a className="btn-primary px-3 py-1.5" href={o.download_url} download={o.name}>Download</a>
            </li>
          ))}
        </ul>
      )}

      <div className="mt-3 flex gap-2">
        {!done && <button className="btn-ghost px-3 py-1.5" onClick={() => api.cancel(job.id).catch(() => undefined)}>Cancel</button>}
        {done && onRemove && <button className="btn-ghost px-3 py-1.5" onClick={onRemove}>Delete now</button>}
      </div>
    </li>
  );
}

function verifiedText(obs: Record<string, unknown>): string {
  const parts: string[] = [];
  if (Array.isArray(obs.size)) parts.push(`${obs.size[0]}×${obs.size[1]}`);
  if (typeof obs.duration === "number") parts.push(`${obs.duration.toFixed(1)} s`);
  if (typeof obs.pages === "number") parts.push(`${obs.pages} page${obs.pages === 1 ? "" : "s"}`);
  if (typeof obs.members === "number") parts.push(`${obs.members} files`);
  return parts.length ? ` · verified ${parts.join(", ")}` : " · verified";
}
