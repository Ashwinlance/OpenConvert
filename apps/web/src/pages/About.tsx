import { useEffect, useState } from "react";
import { api, type Config, type Engine } from "../api";
import { humanDuration, humanSize } from "../logic";

export function AboutPage({ config }: { config: Config | null }) {
  const [engines, setEngines] = useState<Engine[]>([]);
  useEffect(() => { api.engines().then(setEngines).catch(() => undefined); }, []);

  return (
    <div className="space-y-6">
      <section className="card p-6">
        <h1 className="text-2xl font-bold">Your files. Your tools. Your control.</h1>
        <ul className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
          {[
            ["No paywalls", "Every feature is available to everyone. There are no premium tiers and no quotas."],
            ["No trackers", "This page loads no analytics, ads or third-party scripts. Fonts are served locally."],
            ["Short retention", config ? `Uploads and results are deleted after ${humanDuration(config.retention_s)}. Download links expire after ${humanDuration(config.download_ttl_s)}.` : "Files are deleted automatically."],
            ["Verified results", "Every output is re-opened and checked before you can download it. We never show fake progress."],
            ["Open source", "AGPL-3.0. You can run your own copy, or use the desktop app offline."],
            ["Honest limits", config ? `Limits come from this machine's hardware and its administrator: up to ${humanSize(config.max_upload_bytes)} per file, ${config.workers} conversions in parallel.` : "Limits come from hardware, not pricing."],
          ].map(([t, d]) => (
            <li key={t} className="rounded-xl bg-raised p-4"><p className="font-semibold">{t}</p><p className="mt-1 text-muted">{d}</p></li>
          ))}
        </ul>
      </section>

      <section className="card p-6" aria-labelledby="eng">
        <h2 id="eng" className="text-lg font-bold">Conversion engines on this installation</h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-muted"><tr><th className="py-2 pr-4">Engine</th><th className="pr-4">Version</th><th className="pr-4">Licence</th><th>Status</th></tr></thead>
            <tbody>
              {engines.map((e) => (
                <tr key={e.id} className="border-t border-line">
                  <td className="py-2 pr-4 font-medium">{e.id}</td>
                  <td className="pr-4 text-muted">{e.version || "—"}</td>
                  <td className="pr-4 text-muted">{e.licence}</td>
                  <td className={e.available ? "text-ok" : "text-danger"}>{e.available ? "Available" : e.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-muted">Tools appear only when their engine is installed and working. Nothing is advertised that this machine can't do.</p>
      </section>
    </div>
  );
}
