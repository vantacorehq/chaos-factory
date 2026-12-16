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

function finiteNumber(value: unknown, field: string): number {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error(`Invalid report field: ${field}`);
  }
  return value;
}

function safeInteger(value: unknown, field: string): number {
  const number = finiteNumber(value, field);
  if (!Number.isSafeInteger(number)) throw new Error(`Field ${field} must be a safe integer`);
  return number;
}

export function parseReport(input: unknown): ExperimentReport {
  if (!isRecord(input)) throw new Error("Report must be a JSON object");
  if (input.schema_version !== 1) throw new Error("Unsupported report schema version");
  if (!isRecord(input.scenario) || typeof input.scenario.name !== "string" ||
      input.scenario.name.trim().length === 0) {
    throw new Error("Missing scenario name");
  }

  safeInteger(input.seed, "seed");
  const totalOffered = safeInteger(input.total_offered, "total_offered");
  const totalAccepted = safeInteger(input.total_accepted, "total_accepted");
  const totalDropped = safeInteger(input.total_dropped, "total_dropped");
  const availability = finiteNumber(input.availability, "availability");
  const meanLatency = finiteNumber(input.mean_latency_ms, "mean_latency_ms");
  const p95Latency = finiteNumber(input.p95_latency_ms, "p95_latency_ms");
  const score = finiteNumber(input.resilience_score, "resilience_score");

  if (totalOffered < 0 || totalAccepted < 0 || totalDropped < 0 ||
      totalAccepted > totalOffered || totalDropped !== totalOffered - totalAccepted) {
    throw new Error("Report request totals are inconsistent");
  }
  if (availability < 0 || availability > 1 || meanLatency < 0 || p95Latency < 0 ||
      score < 0 || score > 100) {
    throw new Error("Report metrics are outside supported ranges");
  }
  if (!Array.isArray(input.samples) || input.samples.length === 0 ||
      !Array.isArray(input.events)) {
    throw new Error("Report samples and events must be non-empty/valid arrays");
  }

  let previousSecond = -1;
  let offeredSum = 0;
  let acceptedSum = 0;
  let droppedSum = 0;
  for (const [index, raw] of input.samples.entries()) {
    if (!isRecord(raw)) throw new Error(`Invalid sample at index ${index}`);
    const second = safeInteger(raw.second, `samples[${index}].second`);
    const offered = safeInteger(raw.offered, `samples[${index}].offered`);
    const accepted = safeInteger(raw.accepted, `samples[${index}].accepted`);
    const dropped = safeInteger(raw.dropped, `samples[${index}].dropped`);
    const latency = finiteNumber(raw.latency_ms, `samples[${index}].latency_ms`);
    if (second <= previousSecond || offered < 0 || accepted < 0 || dropped < 0 ||
        accepted > offered || dropped !== offered - accepted || latency < 0) {
      throw new Error(`Sample ${index} violates telemetry invariants`);
    }
    previousSecond = second;
    offeredSum += offered;
    acceptedSum += accepted;
    droppedSum += dropped;
    if (![offeredSum, acceptedSum, droppedSum].every(Number.isSafeInteger)) {
      throw new Error("Sample totals exceed the safe integer range");
    }
  }
  if (offeredSum !== totalOffered || acceptedSum !== totalAccepted ||
      droppedSum !== totalDropped) {
    throw new Error("Per-second samples do not match report totals");
  }

  for (const [index, raw] of input.events.entries()) {
    if (!isRecord(raw)) throw new Error(`Invalid event at index ${index}`);
    const second = safeInteger(raw.second, `events[${index}].second`);
    const value = finiteNumber(raw.value, `events[${index}].value`);
    if (second < 0 || typeof raw.kind !== "string" ||
        !["latency", "request_loss", "capacity"].includes(raw.kind) || value < 0) {
      throw new Error(`Event ${index} violates event invariants`);
    }
  }

  const calculatedAvailability = totalOffered === 0 ? 1 : totalAccepted / totalOffered;
  if (Math.abs(calculatedAvailability - availability) > 0.00001) {
    throw new Error("Report availability does not match request totals");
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
