import { useEffect, useState } from "react";
import { api, TERMINAL, type Job } from "../api";
import { JobCard } from "../components/JobCard";

export function HistoryPage() {
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    let timer: number;
    const load = async () => {
      try {
        const list = await api.jobs();
        if (!alive) return;
        setJobs(list);
        setError(null);
        // Refresh while anything is still running; download links are re-signed on every fetch.
        timer = window.setTimeout(load, list.some((j) => !TERMINAL.includes(j.status)) ? 1500 : 30000);
      } catch (e) {
        if (alive) setError((e as Error).message);
      }
    };
    load();
    return () => { alive = false; clearTimeout(timer); };
  }, []);

  const remove = async (id: string) => {
    await api.deleteJob(id);
    setJobs((j) => j?.map((x) => (x.id === id ? { ...x, status: "expired", outputs: [] } : x)) ?? null);
  };

  const visible = jobs?.filter((j) => j.status !== "expired") ?? [];
  return (
    <section aria-labelledby="h">
      <div className="mb-4 flex items-baseline justify-between">
        <h1 id="h" className="text-2xl font-bold">History</h1>
        <p className="text-sm text-muted">Only this browser session can see these jobs.</p>
      </div>
      {error && <p className="text-danger" role="alert">{error}</p>}
      {jobs === null && !error && <p className="text-muted">Loading…</p>}
      {jobs !== null && visible.length === 0 && (
        <div className="card p-8 text-center text-muted">No conversions yet — or they have already been deleted for your privacy.</div>
      )}
      <ul className="space-y-3">{visible.map((j) => <JobCard key={j.id} job={j} onRemove={() => remove(j.id)} />)}</ul>
    </section>
  );
}
