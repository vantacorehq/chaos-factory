package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestRunWritesAggregateJSON(t *testing.T) {
	path := filepath.Join(t.TempDir(), "report.json")
	data := `{
		"schema_version": 1,
		"total_offered": 8,
		"total_accepted": 7,
		"total_dropped": 1,
		"availability": 0.875,
		"samples": [
			{"second": 0, "offered": 4, "accepted": 3, "dropped": 1, "latency_ms": 12},
			{"second": 1, "offered": 4, "accepted": 4, "dropped": 0, "latency_ms": 18}
		]
	}`
	if err := os.WriteFile(path, []byte(data), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := run(path); err != nil {
		t.Fatal(err)
	}
}

func TestRunRejectsMalformedReport(t *testing.T) {
	path := filepath.Join(t.TempDir(), "broken.json")
	if err := os.WriteFile(path, []byte("{"), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := run(path); err == nil {
		t.Fatal("expected malformed report error")
	}
}

func TestRunRejectsIncompleteReportEnvelope(t *testing.T) {
	path := filepath.Join(t.TempDir(), "incomplete.json")
	data := `{"samples":[{"second":0,"offered":1,"accepted":1,"dropped":0,"latency_ms":1}]}`
	if err := os.WriteFile(path, []byte(data), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := run(path); err == nil {
		t.Fatal("expected incomplete report envelope error")
	}
}
