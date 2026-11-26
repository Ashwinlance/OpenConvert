import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
const __dirname = path.dirname(fileURLToPath(import.meta.url));

const F = (name: string) => path.join(__dirname, ".fixtures", name);

async function addFiles(page: Page, ...names: string[]) {
  await page.getByTestId("file-input").setInputFiles(names.map(F));
  await expect(page.getByTestId("detected")).toHaveCount(names.length);
}

async function startAndDownload(page: Page, expectedCount = 1) {
  await page.getByTestId("start").click();
  const jobs = page.getByTestId("job");
  await expect(jobs).toHaveCount(expectedCount);
  for (let i = 0; i < expectedCount; i++) await expect(jobs.nth(i)).toHaveAttribute("data-status", "completed");
  const [download] = await Promise.all([page.waitForEvent("download"), jobs.first().getByRole("link", { name: "Download" }).click()]);
  const file = await download.path();
  return { name: download.suggestedFilename(), bytes: fs.readFileSync(file!) };
}

test.beforeEach(async ({ page }) => {
  const token = process.env.OC_E2E_TOKEN;
  if (token) {  // same injection the Tauri shell performs before any page script runs
    await page.addInitScript((t) => { (window as any).__OPENCONVERT__ = { token: t, desktop: true }; }, token);
  }
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Convert files privately/ })).toBeVisible();
});

test("image: PNG → WebP with a real download", async ({ page }) => {
  await addFiles(page, "picture.png");
  await expect(page.getByTestId("detected")).toHaveText("PNG");
  await page.getByRole("radio", { name: "Convert" }).click();
  await page.getByRole("radio", { name: "WEBP" }).click();
  const { name, bytes } = await startAndDownload(page);
  expect(name).toBe("picture.webp");
  expect(bytes.subarray(0, 4).toString()).toBe("RIFF");
  expect(bytes.subarray(8, 12).toString()).toBe("WEBP");
  await expect(page.getByTestId("job")).toContainText("verified 640×400");
});

test("PDF: merge two documents into one", async ({ page }) => {
  await addFiles(page, "three-pages.pdf", "two-pages.pdf");
  await page.getByRole("radio", { name: /Merge PDFs \(2 files\)/ }).click();
  const { name, bytes } = await startAndDownload(page);
  expect(name).toBe("merged.pdf");
  expect(bytes.subarray(0, 5).toString()).toBe("%PDF-");
  await expect(page.getByTestId("job")).toContainText("5 pages");
});

test("audio: WAV → MP3 with a chosen bitrate", async ({ page }) => {
  await addFiles(page, "tone.wav");
  await page.getByRole("radio", { name: "Convert" }).click();
  await page.getByRole("radio", { name: "MP3" }).click();
  await page.getByLabel("Audio bitrate (kbps)").selectOption("128");
  const { name, bytes } = await startAndDownload(page);
  expect(name).toBe("tone.mp3");
  const id3 = bytes.subarray(0, 3).toString() === "ID3";
  const frameSync = bytes[0] === 0xff && (bytes[1] & 0xe0) === 0xe0;
  expect(id3 || frameSync).toBe(true);
  await expect(page.getByTestId("job")).toContainText("3.0 s");
});

test("video: MP4 → WebM, progress reaches done", async ({ page }) => {
  await addFiles(page, "clip.mp4");
  await page.getByRole("radio", { name: "Convert" }).click();
  await page.getByRole("radio", { name: "WEBM" }).click();
  await page.getByRole("button", { name: /Advanced settings/ }).click();
  await page.getByLabel("Preset").selectOption("veryfast");
  const { name, bytes } = await startAndDownload(page);
  expect(name).toBe("clip.webm");
  expect(bytes.subarray(0, 4).equals(Buffer.from([0x1a, 0x45, 0xdf, 0xa3]))).toBe(true);
});

test("content beats extension: a PNG named .pdf is detected as PNG", async ({ page }) => {
  await addFiles(page, "really-a-png.pdf");
  await expect(page.getByTestId("detected")).toHaveText("PNG");
  await expect(page.getByText("actually PNG")).toBeVisible();
  await expect(page.getByRole("radio", { name: "Rotate pages" })).toHaveCount(0);
});

test("required settings gate the start button (PDF password)", async ({ page }) => {
  await addFiles(page, "two-pages.pdf");
  await page.getByRole("radio", { name: "Add password" }).click();
  await expect(page.getByTestId("start")).toBeDisabled();
  await page.getByLabel(/Password/).fill("correct horse");
  await expect(page.getByTestId("start")).toBeEnabled();
  const { bytes } = await startAndDownload(page);
  expect(bytes.toString("latin1")).toContain("/Encrypt");
  await expect(page.getByText("correct horse")).toHaveCount(0);
});

test("batch: three files convert as three verified jobs, then appear in history", async ({ page }) => {
  await page.getByTestId("file-input").setInputFiles([F("picture.png"), F("picture.png"), F("picture.png")]);
  await expect(page.getByTestId("detected")).toHaveCount(3);
  await page.getByRole("radio", { name: "Convert" }).click();
  await page.getByRole("radio", { name: "JPG" }).click();
  await startAndDownload(page, 3);
  await page.getByRole("link", { name: "History" }).click();
  await expect(page.getByRole("heading", { name: "History" })).toBeVisible();
  expect(await page.getByTestId("job").count()).toBeGreaterThanOrEqual(3);
});

test("keyboard only: choose action and start without a mouse", async ({ page }) => {
  await addFiles(page, "picture.png");
  const gif = page.getByRole("radio", { name: "GIF" });
  await gif.focus();
  await page.keyboard.press("Enter");
  await expect(gif).toHaveAttribute("aria-checked", "true");
  await page.getByTestId("start").focus();
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("job")).toHaveAttribute("data-status", "completed");
});

test("privacy page lists engines and honest limits; no third-party requests @mobile", async ({ page }) => {
  const foreign: string[] = [];
  page.on("request", (r) => { if (!r.url().startsWith("http://127.0.0.1")) foreign.push(r.url()); });
  await page.goto("/about");
  await expect(page.getByRole("cell", { name: "ffmpeg" })).toBeVisible();
  await expect(page.getByText(/deleted after 10 minutes/)).toBeVisible();
  await page.goto("/");
  expect(foreign).toEqual([]);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
});

test("mobile layout: full flow works on a phone viewport @mobile", async ({ page }) => {
  await addFiles(page, "picture.png");
  await page.getByRole("radio", { name: "JPG" }).click();
  await page.getByTestId("start").click();
  await expect(page.getByTestId("job")).toHaveAttribute("data-status", "completed");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
});
