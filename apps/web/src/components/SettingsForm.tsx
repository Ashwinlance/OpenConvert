/** Settings form generated from a capability's JSON-Schema options. No hand-written per-converter forms. */
import { useId, useState } from "react";
import type { OptionSpec, Schema } from "../api";
import { optionLabel, PRIMARY_OPTIONS } from "../logic";

type Values = Record<string, unknown>;

export function SettingsForm({ schema, values, onChange }: { schema: Schema; values: Values; onChange: (v: Values) => void }) {
  const [advanced, setAdvanced] = useState(false);
  const entries = Object.entries(schema.properties ?? {});
  if (!entries.length) return <p className="text-sm text-muted">No settings needed for this operation.</p>;
  const required = new Set(schema.required ?? []);
  const primary = entries.filter(([k]) => PRIMARY_OPTIONS.has(k) || required.has(k));
  const rest = entries.filter(([k]) => !PRIMARY_OPTIONS.has(k) && !required.has(k));
  const set = (k: string, v: unknown) => onChange({ ...values, [k]: v });

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        {primary.map(([k, spec]) => (
          <Field key={k} name={k} spec={spec} required={required.has(k)} value={values[k]} onChange={(v) => set(k, v)} />
        ))}
      </div>
      {rest.length > 0 && (
        <div>
          <button type="button" className="text-sm font-semibold text-accent hover:underline"
            aria-expanded={advanced} onClick={() => setAdvanced(!advanced)}>
            {advanced ? "Hide advanced settings" : `Advanced settings (${rest.length})`}
          </button>
          {advanced && (
            <div className="mt-3 grid gap-4 sm:grid-cols-2">
              {rest.map(([k, spec]) => (
                <Field key={k} name={k} spec={spec} required={false} value={values[k]} onChange={(v) => set(k, v)} />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export function defaults(schema: Schema): Values {
  const v: Values = {};
  for (const [k, s] of Object.entries(schema.properties ?? {})) if (s.default !== undefined && s.default !== null) v[k] = s.default;
  return v;
}

function Field({ name, spec, value, required, onChange }:
  { name: string; spec: OptionSpec; value: unknown; required: boolean; onChange: (v: unknown) => void }) {
  const id = useId();
  const label = optionLabel(name) + (required ? " *" : "");
  const hint = spec.description ? <p className="mt-1 text-xs text-muted">{spec.description}</p> : null;

  if (spec.type === "boolean") {
    return (
      <label htmlFor={id} className="flex cursor-pointer items-start gap-3 rounded-xl border border-line p-3">
        <input id={id} type="checkbox" className="mt-0.5 h-4 w-4 accent-[#39D6C5]" checked={Boolean(value)}
          onChange={(e) => onChange(e.target.checked)} />
        <span><span className="text-sm font-medium">{optionLabel(name)}</span>{hint}</span>
      </label>
    );
  }
  if (spec.enum) {
    return (
      <div>
        <label htmlFor={id} className="label">{label}</label>
        <select id={id} className="field" value={String(value ?? spec.default ?? "")}
          onChange={(e) => {
            const raw = e.target.value;
            const match = spec.enum!.find((o) => String(o) === raw);
            onChange(match ?? raw);
          }}>
          {spec.enum.map((o) => (
            <option key={String(o)} value={String(o)}>{enumLabel(name, o)}</option>
          ))}
        </select>
        {hint}
      </div>
    );
  }
  if (spec.type === "integer" || spec.type === "number") {
    const slider = (name === "quality" || name === "crf") && spec.minimum !== undefined && spec.maximum !== undefined;
    return (
      <div>
        <label htmlFor={id} className="label">{label}{slider ? `: ${value ?? spec.default}` : ""}</label>
        <input id={id} className={slider ? "w-full accent-[#39D6C5]" : "field"} type={slider ? "range" : "number"}
          min={spec.minimum} max={spec.maximum} step={spec.type === "integer" ? 1 : 0.1}
          value={value === undefined || value === null ? "" : String(value)}
          onChange={(e) => onChange(e.target.value === "" ? undefined : Number(e.target.value))} />
        {hint}
      </div>
    );
  }
  const secret = name.includes("password");
  return (
    <div>
      <label htmlFor={id} className="label">{label}</label>
      <input id={id} className="field" type={secret ? "password" : "text"} autoComplete={secret ? "new-password" : "off"}
        value={value === undefined || value === null ? "" : String(value)} required={required}
        placeholder={name === "pages" ? "e.g. 1-3,5" : name === "background" ? "#ffffff" : undefined}
        onChange={(e) => onChange(e.target.value === "" ? undefined : e.target.value)} />
      {hint}
    </div>
  );
}

function enumLabel(name: string, v: unknown): string {
  if (v === 0 && ["max_height", "fps", "sample_rate", "channels", "audio_bitrate_kbps"].includes(name)) return "Keep original / auto";
  if (name === "max_height") return `${v}p`;
  if (name === "channels") return v === 1 ? "Mono" : v === 2 ? "Stereo" : String(v);
  if (v === "auto") return "Automatic";
  return String(v);
}
