export interface Sample {
  second: number;
  offered: number;
  accepted: number;
  dropped: number;
  latency_ms: number;
}

export interface ExperimentReport {
  schema_version: number;
  scenario: { name: string };
  seed: number;
  total_offered: number;
  total_accepted: number;
  total_dropped: number;
  availability: number;
  mean_latency_ms: number;
  p95_latency_ms: number;
  resilience_score: number;
  samples: Sample[];
  events: Array<{ second: number; kind: string; value: number }>;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function parseReport(input: unknown): ExperimentReport {
  if (!isRecord(input)) throw new Error("Report must be a JSON object");
  if (input.schema_version !== 1) throw new Error("Unsupported report schema version");
  if (!isRecord(input.scenario) || typeof input.scenario.name !== "string") {
    throw new Error("Missing scenario name");
  }

  const numeric = ["seed", "total_offered", "total_accepted", "total_dropped",
    "availability", "mean_latency_ms", "p95_latency_ms", "resilience_score"] as const;
  for (const key of numeric) {
    if (typeof input[key] !== "number" || !Number.isFinite(input[key])) {
      throw new Error(`Invalid report field: ${key}`);
    }
  }
  if (!Array.isArray(input.samples) || !Array.isArray(input.events)) {
    throw new Error("Report samples and events must be arrays");
  }
  const totalOffered = input.total_offered as number;
  const totalAccepted = input.total_accepted as number;
  const totalDropped = input.total_dropped as number;
  if (totalAccepted + totalDropped !== totalOffered) {
    throw new Error("Report request totals are inconsistent");
  }

  let previousSecond = -1;
  for (const [index, raw] of input.samples.entries()) {
    if (!isRecord(raw)) throw new Error(`Invalid sample at index ${index}`);
    const values = ["second", "offered", "accepted", "dropped", "latency_ms"] as const;
    for (const key of values) {
      if (typeof raw[key] !== "number" || !Number.isFinite(raw[key])) {
        throw new Error(`Invalid sample ${index} field: ${key}`);
      }
    }
    const second = raw.second as number;
    const offered = raw.offered as number;
    const accepted = raw.accepted as number;
    const dropped = raw.dropped as number;
    const latency = raw.latency_ms as number;
    if (second <= previousSecond || offered < 0 || accepted < 0 ||
        dropped < 0 || accepted + dropped !== offered || latency < 0) {
      throw new Error(`Sample ${index} violates telemetry invariants`);
    }
    previousSecond = second;
  }
  return input as unknown as ExperimentReport;
}

export function renderReport(report: ExperimentReport, root: HTMLElement): void {
  root.replaceChildren();
  const heading = document.createElement("h1");
  heading.textContent = report.scenario.name;
  const metrics = document.createElement("dl");
  const entries: Array<[string, string]> = [
    ["Resilience score", `${report.resilience_score.toFixed(2)} / 100`],
    ["Availability", `${(report.availability * 100).toFixed(2)}%`],
    ["Accepted requests", String(report.total_accepted)],
    ["Dropped requests", String(report.total_dropped)],
    ["Mean latency", `${report.mean_latency_ms.toFixed(2)} ms`],
    ["P95 latency", `${report.p95_latency_ms.toFixed(2)} ms`],
    ["Replay seed", String(report.seed)]
  ];
  for (const [label, value] of entries) {
    const term = document.createElement("dt");
    term.textContent = label;
    const detail = document.createElement("dd");
    detail.textContent = value;
    metrics.append(term, detail);
  }
  const table = document.createElement("table");
  const header = document.createElement("tr");
  for (const label of ["Second", "Offered", "Accepted", "Dropped", "Latency (ms)"]) {
    const cell = document.createElement("th");
    cell.textContent = label;
    header.append(cell);
  }
  table.append(header);
  for (const sample of report.samples) {
    const row = document.createElement("tr");
    for (const value of [sample.second, sample.offered, sample.accepted, sample.dropped, sample.latency_ms]) {
      const cell = document.createElement("td");
      cell.textContent = String(value);
      row.append(cell);
    }
    table.append(row);
  }
  root.append(heading, metrics, table);
}

export function attachFileInput(input: HTMLInputElement, root: HTMLElement): void {
  input.addEventListener("change", async () => {
    const file = input.files?.[0];
    if (!file) return;
    try {
      const report = parseReport(JSON.parse(await file.text()) as unknown);
      renderReport(report, root);
    } catch (error) {
      root.textContent = error instanceof Error ? error.message : "Unable to load report";
    }
  });
}
