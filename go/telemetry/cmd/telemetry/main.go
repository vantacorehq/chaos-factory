package main

import (
	"encoding/json"
	"fmt"
	"os"

	"github.com/VantaCoreHQ/chaos-factory/go/telemetry"
)

type reportEnvelope struct {
	Samples json.RawMessage `json:"samples"`
}

func main() {
	if len(os.Args) != 2 {
		fmt.Fprintln(os.Stderr, "usage: cf-telemetry REPORT.json")
		os.Exit(2)
	}
	if err := run(os.Args[1]); err != nil {
		fmt.Fprintln(os.Stderr, "error:", err)
		os.Exit(2)
	}
}

func run(path string) error {
	data, err := os.ReadFile(path)
	if err != nil {
		return fmt.Errorf("read report: %w", err)
	}
	var envelope reportEnvelope
	if err := json.Unmarshal(data, &envelope); err != nil {
		return fmt.Errorf("decode report: %w", err)
	}
	samples, err := telemetry.Decode(envelope.Samples)
	if err != nil {
		return err
	}
	summary, err := telemetry.Aggregate(samples)
	if err != nil {
		return err
	}
	encoder := json.NewEncoder(os.Stdout)
	encoder.SetIndent("", "  ")
	return encoder.Encode(summary)
}
