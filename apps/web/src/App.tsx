import { useEffect, useMemo, useState } from "react";
import { api, desktop, type Capability, type Config } from "./api";
import { Wordmark } from "./components/Logo";
import { fmtLabel } from "./logic";
import { AboutPage } from "./pages/About";
import { ConvertPage } from "./pages/Convert";
import { HistoryPage } from "./pages/History";

const ROUTES = [
  { path: "/", label: "Convert" },
  { path: "/history", label: "History" },
  { path: "/about", label: "Privacy & engines" },
];

function usePath(): [string, (p: string) => void] {
  const [path, setPath] = useState(window.location.pathname);
  useEffect(() => {
    const on = () => setPath(window.location.pathname);
    window.addEventListener("popstate", on);
    return () => window.removeEventListener("popstate", on);
  }, []);
  return [path, (p) => { window.history.pushState({}, "", p); setPath(p); window.scrollTo(0, 0); }];
}

export default function App() {
  const [path, go] = usePath();
  const [caps, setCaps] = useState<Capability[]>([]);
  const [config, setConfig] = useState<Config | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.capabilities(), api.config()])
      .then(([c, cfg]) => { setCaps(c); setConfig(cfg); })
      .catch((e) => setLoadError((e as Error).message));
  }, []);

  useEffect(() => {
    const label = ROUTES.find((r) => r.path === path)?.label ?? "Convert";
    document.title = path === "/" ? "OpenConvert — convert files privately" : `${label} · OpenConvert`;
  }, [path]);

  const families = useMemo(() => {
    const kinds: [string, RegExp][] = [["Images", /^(jpg|png|webp|avif|gif|bmp|tiff|ico)$/], ["Audio", /^(mp3|wav|flac|ogg|opus|m4a|aac)$/],
      ["Video", /^(mp4|mov|mkv|webm|avi)$/], ["PDF", /^pdf$/],
      ["Documents", /^(docx|doc|odt|rtf|txt|xlsx|xls|ods|csv|pptx|ppt|odp)$/], ["E-books", /^(epub|mobi|azw3|fb2)$/],
      ["Archives", /^(zip|tar|tgz|7z|rar)$/]];
    const all = new Set(caps.flatMap((c) => c.inputs));
    return kinds.map(([k, re]) => [k, [...all].filter((f) => re.test(f)).map(fmtLabel)] as const).filter(([, f]) => f.length);
  }, [caps]);

  return (
    <div className="min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 btn-primary">Skip to content</a>
      <header className="border-b border-line">
        <nav className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-4" aria-label="Main">
          <a href="/" onClick={(e) => { e.preventDefault(); go("/"); }} aria-label="OpenConvert home"><Wordmark /></a>
          <ul className="flex gap-1">
            {ROUTES.map((r) => (
              <li key={r.path}>
                <a href={r.path} aria-current={path === r.path ? "page" : undefined}
                  onClick={(e) => { e.preventDefault(); go(r.path); }}
                  className={`rounded-lg px-3 py-2 text-sm font-medium hover:bg-raised focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-electric ${path === r.path ? "text-accent" : "text-muted"}`}>
                  {r.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
      </header>

      <main id="main" className="mx-auto max-w-5xl px-4 py-8">
        {path === "/" && (
          <div className="mb-8">
            <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">Convert files <span className="text-accent">privately</span>.</h1>
            <p className="mt-2 max-w-2xl text-muted">Your files. Your tools. Your control. Open source, no paid tiers, no trackers — and every result is verified before you download it.</p>
            {families.length > 0 && (
              <ul className="mt-5 flex flex-wrap gap-2 text-xs" aria-label="Supported file families">
                {families.map(([k, f]) => (
                  <li key={k} className="rounded-full border border-line px-3 py-1 text-muted" title={f.join(", ")}>
                    <span className="font-semibold text-ink">{k}</span> · {f.length === 1 ? f[0] : `${f.length} formats`}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        {loadError && <p className="card mb-6 p-4 text-danger" role="alert">Could not reach the OpenConvert server: {loadError}</p>}
        {path === "/" && <ConvertPage caps={caps} config={config} />}
        {path === "/history" && <HistoryPage />}
        {path === "/about" && <AboutPage config={config} />}
        {!ROUTES.some((r) => r.path === path) && (
          <div className="card p-8 text-center"><p>Page not found.</p><button className="btn-ghost mt-4" onClick={() => go("/")}>Go to converter</button></div>
        )}
      </main>

      <footer className="mx-auto max-w-5xl px-4 pb-10 text-xs text-muted">
        OpenConvert · AGPL-3.0 · {desktop() ? "running on this computer — files never leave it" : "files are processed on this server and deleted automatically"}
      </footer>
    </div>
  );
}
