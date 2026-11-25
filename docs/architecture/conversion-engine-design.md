# Conversion Engine Design

## 1. Lifecycle (every conversion)

`discover → identify → validate → match capability → configure → create job → allocate resources → execute → verify output → collect metadata → deliver → clean up`

Job states:

```
CREATED → INGESTING → VALIDATING → QUEUED → RUNNING → VERIFYING → COMPLETED → EXPIRED → PURGED
                │            │          │         │          │
                └──── REJECTED (invalid/unsupported/over policy)
                                        ├── CANCELLED (user)
                                        └── FAILED ──(retryable & attempts < max)──► QUEUED
```
`FAILED` stores a stable `error_code` (`unsupported_pair`, `input_corrupt`, `engine_timeout`, `engine_crash`, `resource_limit`, `output_invalid`, `password_required`, …) plus a human message. No silent fallbacks.

## 2. Adapter interface

```python
class EngineAdapter(Protocol):
    id: str                                   # "ffmpeg", "pillow", "pypdf", ...
    def probe(self) -> EngineInfo: ...        # available? version? build flags (e.g. has libx265)
    def capabilities(self) -> list[Capability]: ...   # (in_fmt, out_fmt | operation, options schema)
    def plan(self, task: TaskSpec) -> ExecutionPlan:   # validated options → argv or callable
    def run(self, plan: ExecutionPlan, ctx: RunContext) -> RunResult  # streams progress via ctx.report(fraction)
    def verify(self, output: Path, task: TaskSpec) -> Verification   # format, dims/duration/pages
```

- `probe()` makes availability **real**: a capability is offered only if the engine exists *and* the needed build feature is present (e.g. AVIF only when Pillow reports `features.check("avif")`). This prevents "settings the engine cannot honour".
- `plan()` produces an **argv list** (never a shell string). Option values are typed and range-checked from the JSON Schema; enums map to fixed argv fragments.
- `RunContext` carries scratch dir, timeouts, rlimits, cancellation token and progress callback.

## 3. Planner (multi-step conversions)

The registry forms a directed graph `format →(engine, cost)→ format`. For a request `docx → jpg` the planner runs a cheapest-path search (Dijkstra on cost = expected time × quality penalty) → `docx →(libreoffice) pdf →(pdfium) jpg`. Each edge becomes a task in the job; intermediates live in the job's scratch dir. Max path length 3 to avoid quality-destroying chains.

## 4. Jobs and tasks

A job is a DAG of tasks: `import` (upload, local path, URL later) → one or more `process` (convert, compress, merge, split, …) → `export` (download link, local folder, zip bundle). This mirrors the proven import/process/export idea seen in public converter APIs, with our own schema.

## 5. Verification

| Kind | Checks |
|---|---|
| image | opens, expected format, dimensions (after resize), mode/alpha policy |
| audio/video | full decode to null sink without errors, duration within tolerance, expected codecs/streams |
| pdf | parses, page count expectation, encryption state |
| office/ebook | opens with a second parser where available (e.g. PDF output via pypdf), non-zero pages |
| archive | lists members, counts match, no unsafe paths |

Phase 1 spike already implements these checks for verified engines (`spikes/engine_verification.py`).

## 6. Progress

- FFmpeg: `-progress pipe:1` → `out_time_us / duration`.
- Page-based engines: pages processed / total.
- Opaque engines (LibreOffice, Calibre): indeterminate spinner + elapsed time — never a fake percentage.
