import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import type { Schema } from "../api";
import { defaults, SettingsForm } from "./SettingsForm";

const schema: Schema = {
  properties: {
    quality: { type: "integer", minimum: 1, maximum: 100, default: 90 },
    max_height: { type: "integer", enum: [0, 1080, 720], default: 0 },
    password: { type: "string", pattern: ".{1,128}" },
    strip_metadata: { type: "boolean", default: true, description: "Remove EXIF" },
    sample_rate: { type: "integer", enum: [0, 44100], default: 0 },
  },
  required: ["password"],
};

function Harness({ onValues }: { onValues: (v: Record<string, unknown>) => void }) {
  const [v, setV] = useState(defaults(schema));
  return <SettingsForm schema={schema} values={v} onChange={(n) => { setV(n); onValues(n); }} />;
}

describe("SettingsForm (generated from JSON Schema)", () => {
  it("fills defaults but not empty required fields", () => {
    expect(defaults(schema)).toEqual({ quality: 90, max_height: 0, strip_metadata: true, sample_rate: 0 });
  });

  it("renders the right control per type, keeps typed values, hides advanced options", async () => {
    let last: Record<string, unknown> = {};
    render(<Harness onValues={(v) => (last = v)} />);
    const user = userEvent.setup();

    expect(screen.getByLabelText(/Quality: 90/)).toHaveAttribute("type", "range");
    expect(screen.getByLabelText(/Password \*/)).toHaveAttribute("type", "password");

    await user.selectOptions(screen.getByLabelText("Max height"), "720");
    expect(last.max_height).toBe(720);                 // number, not the string "720"

    await user.type(screen.getByLabelText(/Password/), "abc");
    expect(last.password).toBe("abc");

    expect(screen.queryByLabelText("Remove metadata")).toBeNull();       // advanced: hidden
    await user.click(screen.getByRole("button", { name: /Advanced settings \(2\)/ }));
    await user.click(screen.getByLabelText(/Remove metadata/));
    expect(last.strip_metadata).toBe(false);
    expect(screen.getByLabelText("Sample rate (Hz)")).toHaveDisplayValue("Keep original / auto");
  });

  it("says when nothing is configurable", () => {
    render(<SettingsForm schema={{ properties: {} }} values={{}} onChange={() => undefined} />);
    expect(screen.getByText(/No settings needed/)).toBeInTheDocument();
  });
});
