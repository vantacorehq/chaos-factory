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

test("rejects sample totals that disagree with report totals", () => {
  const broken = { ...valid, samples: [{ ...valid.samples[0], offered: 4, dropped: 2 }] };
  assert.throws(() => parseReport(broken), /do not match/);
});

test("rejects unsafe integer counters", () => {
  const broken = { ...valid, total_offered: Number.MAX_SAFE_INTEGER + 1 };
  assert.throws(() => parseReport(broken), /safe integer/);
});

test("rejects invalid fault event types", () => {
  const broken = { ...valid, events: [{ second: 0, kind: "unknown", value: 1 }] };
  assert.throws(() => parseReport(broken), /event invariants/);
});

test("rejects availability that disagrees with totals", () => {
  assert.throws(() => parseReport({ ...valid, availability: 1 }), /availability/);
});
