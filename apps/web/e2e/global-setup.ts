import { execFileSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";
const __dirname = path.dirname(fileURLToPath(import.meta.url));

export const FIXTURES = path.join(__dirname, ".fixtures");

export default function globalSetup() {
  execFileSync(process.env.PYTHON ?? "python", [path.join(__dirname, "make_fixtures.py"), FIXTURES], { stdio: "inherit" });
}
