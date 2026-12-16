import test from "node:test";
import assert from "node:assert/strict";
import { parseReport } from "../dist/report.js";

const valid = {
  schema_version: 1,
  scenario: { name: "test-run" },
  seed: 42,
  total_offered: 3,
  total_accepted: 2,
  total_dropped: 1,
  availability: 2 / 3,
  mean_latency_ms: 12,
  p95_latency_ms: 15,
  resilience_score: 72,
  samples: [
    { second: 0, offered: 3, accepted: 2, dropped: 1, latency_ms: 12 }
  ],
  events: []
};

test("parses a valid experiment report", () => {
  assert.equal(parseReport(valid).scenario.name, "test-run");
});

test("rejects inconsistent report totals", () => {
  assert.throws(() => parseReport({ ...valid, total_dropped: 0 }), /inconsistent/);
});

test("rejects malformed per-second telemetry", () => {
  const broken = {
    ...valid,
    samples: [{ second: 0, offered: 3, accepted: 3, dropped: 0, latency_ms: -1 }]
  };
  assert.throws(() => parseReport(broken), /invariants/);
});

test("rejects unsupported schema versions", () => {
  assert.throws(() => parseReport({ ...valid, schema_version: 9 }), /Unsupported/);
});
