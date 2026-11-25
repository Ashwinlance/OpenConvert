import { describe, expect, it } from "vitest";
import type { Capability, UploadedFile } from "./api";
import { availablePlans, errorText, findCapability, humanDuration, humanSize } from "./logic";

const S = { properties: {} };
const cap = (p: Partial<Capability>): Capability => ({
  engine: "e", operation: "convert", inputs: [], outputs: [], options: S, description: "", multi_input: false, min_inputs: 1, ...p,
});
const IMG = ["jpg", "png", "webp"];
const CAPS: Capability[] = [
  cap({ engine: "pillow", operation: "convert", inputs: IMG, outputs: IMG }),
  cap({ engine: "pillow", operation: "convert", inputs: IMG, outputs: ["pdf"] }),
  cap({ engine: "pillow", operation: "compress", inputs: IMG, outputs: ["same"] }),
  cap({ engine: "pillow", operation: "images-to-pdf", inputs: IMG, outputs: ["pdf"], multi_input: true }),
  cap({ engine: "ffmpeg", operation: "convert", inputs: ["mp4", "mp3"], outputs: ["mp3", "wav"] }),
  cap({ engine: "ffmpeg", operation: "compress", inputs: ["mp4"], outputs: ["same"] }),
  cap({ engine: "pypdf", operation: "merge", inputs: ["pdf"], outputs: ["pdf"], multi_input: true, min_inputs: 2 }),
  cap({ engine: "pypdf", operation: "rotate", inputs: ["pdf"], outputs: ["pdf"] }),
  cap({ engine: "arch", operation: "archive", inputs: ["*"], outputs: ["zip", "tgz"], multi_input: true }),
];
const file = (format: string | null, id = format ?? "x"): UploadedFile =>
  ({ id, name: `f.${format}`, size: 1, format, label: null, kind: null, expires_at: 0 });

describe("findCapability (mirror of server Registry.find)", () => {
  it("resolves convert targets to the right engine", () => {
    expect(findCapability(CAPS, "convert", ["png"], "webp")?.cap.engine).toBe("pillow");
    expect(findCapability(CAPS, "convert", ["png"], "pdf")?.target).toBe("pdf");
    expect(findCapability(CAPS, "convert", ["mp4"], "mp3")?.cap.engine).toBe("ffmpeg");
  });
  it("resolves 'same' outputs to the input format", () => {
    expect(findCapability(CAPS, "compress", ["jpg"], null)?.target).toBe("jpg");
  });
  it("respects multi-input and minimum inputs", () => {
    expect(findCapability(CAPS, "merge", ["pdf"], null)).toBeNull();
    expect(findCapability(CAPS, "merge", ["pdf", "pdf"], null)?.target).toBe("pdf");
    expect(findCapability(CAPS, "rotate", ["pdf", "pdf"], null)).toBeNull();
  });
  it("returns null for unsupported pairs", () => {
    expect(findCapability(CAPS, "convert", ["png"], "mp3")).toBeNull();
  });
});

describe("availablePlans", () => {
  it("offers per-file conversion targets for one image (minus images-to-pdf duplicate)", () => {
    const plans = availablePlans(CAPS, [file("png")]);
    const ops = plans.map((p) => p.op);
    expect(ops).toEqual(["convert", "compress", "archive"]);
    expect(plans[0].targets).toEqual(expect.arrayContaining(["jpg", "webp", "pdf"]));
  });
  it("intersects targets across different formats", () => {
    const plans = availablePlans(CAPS, [file("png", "a"), file("mp4", "b")]);
    expect(plans.find((p) => p.op === "convert")).toBeUndefined(); // png and mp4 share no target
    const compress = plans.find((p) => p.op === "compress");
    expect(compress?.targets).toEqual(["same"]);                    // keep each file's own format
    expect(plans.find((p) => p.op === "archive")?.together).toBe(true);
  });
  it("offers merge only for 2+ PDFs, run together", () => {
    expect(availablePlans(CAPS, [file("pdf")]).some((p) => p.op === "merge")).toBe(false);
    const merge = availablePlans(CAPS, [file("pdf", "a"), file("pdf", "b")]).find((p) => p.op === "merge");
    expect(merge).toMatchObject({ together: true, targets: ["pdf"] });
  });
  it("unknown content can only be packed", () => {
    expect(availablePlans(CAPS, [file(null)]).map((p) => p.op)).toEqual(["archive"]);
  });
  it("is empty without files", () => {
    expect(availablePlans(CAPS, [])).toEqual([]);
  });
});

describe("copy helpers", () => {
  it("formats sizes and durations", () => {
    expect(humanSize(512)).toBe("512 B");
    expect(humanSize(1536)).toBe("1.5 KB");
    expect(humanSize(8 * 1024 ** 3)).toBe("8.0 GB");
    expect(humanDuration(3600)).toBe("60 minutes");
    expect(humanDuration(86400)).toBe("24 hours");
  });
  it("explains error codes without leaking nothing-codes", () => {
    expect(errorText("unsafe_archive")).toMatch(/blocked for safety/);
    expect(errorText("weird_code", "x")).toMatch(/^Something went wrong/);
    expect(errorText("cancelled", "cancelled")).toBe("Cancelled.");
  });
});
