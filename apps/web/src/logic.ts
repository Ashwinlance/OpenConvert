/** Pure UI logic (unit-tested): capability matching, operation/target intersections, copy. */
import type { Capability, JobStatus, UploadedFile } from "./api";

export const OP_LABELS: Record<string, string> = {
  convert: "Convert",
  compress: "Compress",
  resize: "Resize",
  trim: "Trim",
  merge: "Merge PDFs",
  split: "Split PDF",
  rotate: "Rotate pages",
  "extract-pages": "Extract pages",
  "remove-pages": "Remove pages",
  protect: "Add password",
  unlock: "Remove password",
  "images-to-pdf": "Images → one PDF",
  ocr: "Make searchable (OCR)",
  repair: "Repair PDF",
  archive: "Pack into archive",
  extract: "Extract archive",
  "extract-encrypted": "Extract (password)",
};
const OP_ORDER = Object.keys(OP_LABELS);

export const STATUS_TEXT: Record<JobStatus, string> = {
  queued: "Waiting in queue",
  ingesting: "Preparing",
  validating: "Checking file",
  running: "Converting",
  verifying: "Verifying output",
  completed: "Done",
  rejected: "Not possible",
  failed: "Failed",
  cancelled: "Cancelled",
  expired: "Expired",
};

const ERROR_TEXT: Record<string, string> = {
  unsupported_format: "We don't recognise this file's contents, so we can't convert it.",
  format_mismatch: "This file doesn't fit the chosen tool.",
  unsupported_pair: "That conversion isn't available on this OpenConvert installation.",
  invalid_options: "One of the settings isn't valid.",
  input_too_large: "The file is larger than this installation allows.",
  input_corrupt: "The file appears to be damaged or incomplete.",
  unsafe_archive: "The archive was blocked for safety (unsafe paths, links, or it expands too much).",
  password_required: "This file is password-protected. Use “Remove password” first.",
  wrong_password: "The password is incorrect.",
  engine_timeout: "The conversion took longer than the time limit.",
  resource_limit: "The conversion needed more memory than the limit allows.",
  output_invalid: "The result failed our verification check, so it was not delivered.",
  engine_failed: "The conversion engine reported an error.",
  rate_limited: "Too many requests at once — please wait a moment.",
  input_expired: "The uploaded file has expired. Please add it again.",
  cancelled: "Cancelled.",
};

export function errorText(code: string | null | undefined, message?: string | null): string {
  const base = (code && ERROR_TEXT[code]) || "Something went wrong.";
  return message && code !== "cancelled" ? `${base} (${message})` : base;
}

export function humanSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let v = bytes / 1024;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
  return `${v >= 100 ? v.toFixed(0) : v.toFixed(1)} ${units[i]}`;
}

export function humanDuration(seconds: number): string {
  if (seconds < 90) return `${Math.round(seconds)} seconds`;
  if (seconds < 5400) return `${Math.round(seconds / 60)} minutes`;
  return `${Math.round(seconds / 3600)} hours`;
}

const accepts = (c: Capability, fmt: string) => c.inputs.includes("*") || c.inputs.includes(fmt);

/** Mirror of the server's Registry.find(): the capability that will run, and the resolved target. */
export function findCapability(caps: Capability[], op: string, fmts: string[], target: string | null):
  { cap: Capability; target: string } | null {
  const multi = fmts.length > 1;
  for (const c of caps) {
    if (c.operation !== op) continue;
    if (multi && !c.multi_input) continue;
    if (!fmts.every((f) => accepts(c, f)) || fmts.length < c.min_inputs) continue;
    if (c.outputs.length === 1 && c.outputs[0] === "same") {
      if (target === null || target === fmts[0]) return { cap: c, target: fmts[0] };
      continue;
    }
    if (target === null && c.outputs.length === 1) return { cap: c, target: c.outputs[0] };
    if (target !== null && c.outputs.includes(target)) return { cap: c, target };
  }
  return null;
}

export type Plan = { op: string; label: string; targets: string[]; together: boolean };

/**
 * Operations available for the current selection.
 * - Per-file operations (convert, compress…) need every file to support them; targets are intersected.
 * - Multi-input operations (merge, archive…) run once over all files together.
 */
export function availablePlans(caps: Capability[], files: UploadedFile[]): Plan[] {
  const fmts = files.map((f) => f.format ?? "bin");
  if (!fmts.length) return [];
  const plans: Plan[] = [];
  const many = files.length > 1;
  for (const op of new Set(caps.map((c) => c.operation))) {
    if (op === "images-to-pdf" && !many) continue; // a single image → PDF is offered by “Convert”
    const opCaps = caps.filter((c) => c.operation === op);
    const multiCaps = opCaps.filter((c) => c.multi_input && fmts.every((f) => accepts(c, f)) && fmts.length >= c.min_inputs);
    let targets: string[] = [];
    let together = false;
    if (many && multiCaps.length) {
      together = true;
      targets = [...new Set(multiCaps.flatMap((c) => c.outputs))];
    } else {
      // Per file: with several files only single-file capabilities apply; with one file, any that takes one input.
      const usable = opCaps.filter((c) => c.min_inputs <= 1 && (!many || !c.multi_input));
      let acc: string[] | null = null;
      for (const f of new Set(fmts)) {
        const t = new Set(usable.filter((c) => accepts(c, f)).flatMap((c) => c.outputs.map((o) => (o === "same" ? f : o))));
        acc = acc === null ? [...t] : acc.filter((x) => t.has(x));
      }
      targets = acc ?? [];
      // "same" outputs differ per file (e.g. compress jpg + png) — represent them as one "keep format" choice.
      if (many && targets.length === 0 && usable.some((c) => c.outputs[0] === "same") &&
          fmts.every((f) => usable.some((c) => c.outputs[0] === "same" && accepts(c, f)))) {
        targets = ["same"];
      }
    }
    if (targets.length) plans.push({ op, label: OP_LABELS[op] ?? op, targets, together });
  }
  return plans.sort((a, b) => idx(a.op) - idx(b.op));
}

function idx(op: string) {
  const i = OP_ORDER.indexOf(op);
  return i === -1 ? 999 : i;
}

export const FORMAT_LABEL: Record<string, string> = {
  tgz: "TAR.GZ", directory: "Folder (ZIP)", jpg: "JPG", m4a: "M4A", "7z": "7Z", azw3: "AZW3", fb2: "FB2",
};
export const fmtLabel = (f: string) => FORMAT_LABEL[f] ?? f.toUpperCase();

/** Friendly label for an option key. */
export function optionLabel(key: string): string {
  const map: Record<string, string> = {
    crf: "Quality (CRF)", fps: "Frame rate (fps)", dpi: "Resolution (DPI)", max_height: "Max height",
    audio_bitrate_kbps: "Audio bitrate (kbps)", sample_rate: "Sample rate (Hz)", strip_metadata: "Remove metadata",
    auto_orient: "Auto-rotate (EXIF)", keep_animation: "Keep animation", video_codec: "Video codec",
    audio_codec: "Audio codec", start: "Start (seconds)", end: "End (seconds, 0 = end)",
  };
  return map[key] ?? key.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
}

/** Options shown by default; the rest live under “Advanced”. */
export const PRIMARY_OPTIONS = new Set([
  "quality", "width", "height", "crf", "max_height", "audio_bitrate_kbps", "password", "pages", "angle",
  "mode", "ranges", "start", "end", "video_codec",
]);
