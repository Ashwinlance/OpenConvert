/** OpenConvert mark: two opposing arrows (teal → / ← electric blue) forming a conversion loop. Original artwork. */
export function LogoMark({ size = 32, title = "OpenConvert" }: { size?: number; title?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" role="img" aria-label={title}>
      <rect width="64" height="64" rx="15" fill="#101827" stroke="#2D3C57" strokeWidth="1.5" />
      <path d="M15 26a13 13 0 0 1 13-13h12" fill="none" stroke="#39D6C5" strokeWidth="6" strokeLinecap="round" />
      <path d="M38 6l10 7-10 7z" fill="#39D6C5" />
      <path d="M49 38a13 13 0 0 1-13 13H24" fill="none" stroke="#60A5FA" strokeWidth="6" strokeLinecap="round" />
      <path d="M26 44l-10 7 10 7z" fill="#60A5FA" />
    </svg>
  );
}

export function Wordmark() {
  return (
    <span className="flex items-center gap-2.5">
      <LogoMark size={30} />
      <span className="text-lg font-bold tracking-tight">
        Open<span className="text-accent">Convert</span>
      </span>
    </span>
  );
}
