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

function svgElement<K extends keyof SVGElementTagNameMap>(
  name: K,
  attributes: Record<string, string> = {}
): SVGElementTagNameMap[K] {
  const element = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  return element;
}

function appendTrafficChart(report: ExperimentReport, root: HTMLElement): void {
  const section = document.createElement("section");
  section.className = "panel chart-panel";
  const heading = document.createElement("h2");
  heading.textContent = "Request throughput";
  const description = document.createElement("p");
  description.className = "muted";
  description.textContent = "Per-second offered, accepted and dropped requests.";
  const svg = svgElement("svg", {
    viewBox: "0 0 960 340",
    role: "img",
    "aria-label": "Line chart of offered, accepted and dropped requests per second"
  });
  svg.classList.add("traffic-chart");

  const left = 64;
  const top = 24;
  const width = 864;
  const height = 250;
  const maxValue = Math.max(1, ...report.samples.map(sample => sample.offered));
  const x = (index: number): number =>
    left + (report.samples.length === 1 ? width / 2 : index * width / (report.samples.length - 1));
  const y = (value: number): number => top + height - value / maxValue * height;

  for (let tick = 0; tick <= 4; tick += 1) {
    const value = maxValue * tick / 4;
    const line = svgElement("line", {
      x1: String(left), x2: String(left + width), y1: String(y(value)), y2: String(y(value)),
      class: "chart-grid"
    });
    const label = svgElement("text", {
      x: String(left - 12), y: String(y(value) + 5), "text-anchor": "end", class: "chart-label"
    });
    label.textContent = String(Math.round(value));
    svg.append(line, label);
  }

  const series = [
    { key: "offered", label: "Offered", className: "series-offered" },
    { key: "accepted", label: "Accepted", className: "series-accepted" },
    { key: "dropped", label: "Dropped", className: "series-dropped" }
  ] as const;
  for (const item of series) {
    const path = report.samples.map((sample, index) =>
      `${index === 0 ? "M" : "L"} ${x(index).toFixed(2)} ${y(sample[item.key]).toFixed(2)}`
    ).join(" ");
    svg.append(svgElement("path", {
      d: path, class: `chart-line ${item.className}`, fill: "none"
    }));
  }

  const xAxis = svgElement("text", {
    x: String(left + width / 2), y: "326", "text-anchor": "middle", class: "chart-label"
  });
  xAxis.textContent = "Elapsed time (seconds)";
  svg.append(xAxis);

  const legend = document.createElement("div");
  legend.className = "chart-legend";
  for (const item of series) {
    const entry = document.createElement("span");
    entry.className = "legend-entry";
    const marker = document.createElement("i");
    marker.className = item.className;
    const label = document.createElement("span");
    label.textContent = item.label;
    entry.append(marker, label);
    legend.append(entry);
  }
  section.append(heading, description, svg, legend);
  root.append(section);
}

export function renderReport(report: ExperimentReport, root: HTMLElement): void {
  root.replaceChildren();
  const heading = document.createElement("h1");
  heading.textContent = report.scenario.name;
  const metadata = document.createElement("p");
  metadata.className = "muted";
  metadata.textContent = `Deterministic replay · seed ${report.seed} · ${report.samples.length} seconds`;

  const metrics = document.createElement("dl");
  const entries: Array<[string, string]> = [
    ["Resilience score", `${report.resilience_score.toFixed(2)} / 100`],
    ["Availability", `${(report.availability * 100).toFixed(2)}%`],
    ["Accepted requests", String(report.total_accepted)],
    ["Dropped requests", String(report.total_dropped)],
    ["Mean latency", `${report.mean_latency_ms.toFixed(2)} ms`],
    ["P95 latency", `${report.p95_latency_ms.toFixed(2)} ms`]
  ];
  for (const [label, value] of entries) {
    const card = document.createElement("div");
    card.className = "metric-card";
    const term = document.createElement("dt");
    term.textContent = label;
    const detail = document.createElement("dd");
    detail.textContent = value;
    card.append(term, detail);
    metrics.append(card);
  }

  const intro = document.createElement("section");
  intro.className = "report-heading";
  intro.append(heading, metadata, metrics);
  root.append(intro);
  appendTrafficChart(report, root);

  const tablePanel = document.createElement("section");
  tablePanel.className = "panel";
  const tableHeading = document.createElement("h2");
  tableHeading.textContent = "Per-second telemetry";
  const table = document.createElement("table");
  const header = document.createElement("tr");
  for (const label of ["Second", "Offered", "Accepted", "Dropped", "Latency (ms)"]) {
    const cell = document.createElement("th");
    cell.textContent = label;
    header.append(cell);
  }
  const thead = document.createElement("thead");
  thead.append(header);
  const tbody = document.createElement("tbody");
  for (const sample of report.samples) {
    const row = document.createElement("tr");
    for (const value of [
      sample.second, sample.offered, sample.accepted, sample.dropped, sample.latency_ms
    ]) {
      const cell = document.createElement("td");
      cell.textContent = String(value);
      row.append(cell);
    }
    tbody.append(row);
  }
  table.append(thead, tbody);
  tablePanel.append(tableHeading, table);
  root.append(tablePanel);

  const eventPanel = document.createElement("section");
  eventPanel.className = "panel";
  const eventHeading = document.createElement("h2");
  eventHeading.textContent = `Fault event log · ${report.events.length}`;
  const eventList = document.createElement("ol");
  eventList.className = "event-list";
  if (report.events.length === 0) {
    const empty = document.createElement("li");
    empty.textContent = "No injected faults in this experiment.";
    eventList.append(empty);
  } else {
    for (const event of report.events) {
      const item = document.createElement("li");
      item.textContent = `T+${event.second}s · ${event.kind} · ${event.value}`;
      eventList.append(item);
    }
  }
  eventPanel.append(eventHeading, eventList);
  root.append(eventPanel);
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
