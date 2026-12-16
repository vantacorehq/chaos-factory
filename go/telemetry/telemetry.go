// Package telemetry validates and aggregates experiment samples.
package telemetry

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
)

type Sample struct {
	Second    int     `json:"second"`
	Offered   int     `json:"offered"`
	Accepted  int     `json:"accepted"`
	Dropped   int     `json:"dropped"`
	LatencyMS float64 `json:"latency_ms"`
}

type Summary struct {
	SampleCount   int     `json:"sample_count"`
	Offered       int     `json:"offered"`
	Accepted      int     `json:"accepted"`
	Dropped       int     `json:"dropped"`
	Availability  float64 `json:"availability"`
	MeanLatencyMS float64 `json:"mean_latency_ms"`
}

var requiredSampleFields = []string{"second", "offered", "accepted", "dropped", "latency_ms"}

func Decode(data []byte) ([]Sample, error) {
	decoder := json.NewDecoder(bytes.NewReader(data))
	var rawSamples []json.RawMessage
	if err := decoder.Decode(&rawSamples); err != nil {
		return nil, fmt.Errorf("decode telemetry: %w", err)
	}
	var extra any
	if err := decoder.Decode(&extra); err != io.EOF {
		if err == nil {
			return nil, errors.New("telemetry contains trailing JSON data")
		}
		return nil, fmt.Errorf("decode trailing telemetry data: %w", err)
	}
	if len(rawSamples) == 0 {
		return nil, errors.New("telemetry must contain at least one sample")
	}

	samples := make([]Sample, 0, len(rawSamples))
	for i, raw := range rawSamples {
		var fields map[string]json.RawMessage
		if err := json.Unmarshal(raw, &fields); err != nil || fields == nil {
			return nil, fmt.Errorf("sample %d must be a JSON object", i)
		}
		for _, key := range requiredSampleFields {
			if _, exists := fields[key]; !exists {
				return nil, fmt.Errorf("sample %d is missing required field %q", i, key)
			}
		}
		if len(fields) != len(requiredSampleFields) {
			return nil, fmt.Errorf("sample %d contains unknown fields", i)
		}
		var sample Sample
		if err := json.Unmarshal(raw, &sample); err != nil {
			return nil, fmt.Errorf("decode sample %d: %w", i, err)
		}
		if sample.Second < 0 || sample.Offered < 0 || sample.Accepted < 0 ||
			sample.Dropped < 0 || sample.Accepted > sample.Offered ||
			sample.Dropped != sample.Offered-sample.Accepted ||
			math.IsNaN(sample.LatencyMS) || math.IsInf(sample.LatencyMS, 0) ||
			sample.LatencyMS < 0 {
			return nil, fmt.Errorf("sample %d violates telemetry invariants", i)
		}
		if i > 0 && sample.Second <= samples[i-1].Second {
			return nil, fmt.Errorf("sample seconds must be strictly increasing (index %d)", i)
		}
		samples = append(samples, sample)
	}
	return samples, nil
}

func Aggregate(samples []Sample) (Summary, error) {
	if len(samples) == 0 {
		return Summary{}, errors.New("cannot aggregate empty telemetry")
	}
	maxInt := int(^uint(0) >> 1)
	var result Summary
	result.SampleCount = len(samples)
	latencyTotal := 0.0
	for _, sample := range samples {
		if sample.Offered > maxInt-result.Offered ||
			sample.Accepted > maxInt-result.Accepted ||
			sample.Dropped > maxInt-result.Dropped {
			return Summary{}, errors.New("telemetry totals exceed supported integer range")
		}
		result.Offered += sample.Offered
		result.Accepted += sample.Accepted
		result.Dropped += sample.Dropped
		if sample.Accepted > 0 {
			latencyTotal += sample.LatencyMS * float64(sample.Accepted)
			if math.IsInf(latencyTotal, 0) {
				return Summary{}, errors.New("aggregate latency exceeds supported numeric range")
			}
		}
	}
	if result.Offered > 0 {
		result.Availability = float64(result.Accepted) / float64(result.Offered)
	}
	if result.Accepted > 0 {
		result.MeanLatencyMS = latencyTotal / float64(result.Accepted)
	}
	return result, nil
}

type reportEnvelope struct {
	SchemaVersion int             `json:"schema_version"`
	TotalOffered  int             `json:"total_offered"`
	TotalAccepted int             `json:"total_accepted"`
	TotalDropped  int             `json:"total_dropped"`
	Availability  float64         `json:"availability"`
	Samples       json.RawMessage `json:"samples"`
}

// DecodeReport validates the complete report envelope against its telemetry.
func DecodeReport(data []byte) (Summary, error) {
	var report reportEnvelope
	if err := json.Unmarshal(data, &report); err != nil {
		return Summary{}, fmt.Errorf("decode report: %w", err)
	}
	if report.SchemaVersion != 1 {
		return Summary{}, fmt.Errorf("unsupported report schema version %d", report.SchemaVersion)
	}
	samples, err := Decode(report.Samples)
	if err != nil {
		return Summary{}, err
	}
	summary, err := Aggregate(samples)
	if err != nil {
		return Summary{}, err
	}
	if report.TotalOffered != summary.Offered ||
		report.TotalAccepted != summary.Accepted ||
		report.TotalDropped != summary.Dropped {
		return Summary{}, errors.New("report totals do not match per-second telemetry")
	}
	if math.IsNaN(report.Availability) || math.IsInf(report.Availability, 0) ||
		report.Availability < 0 || report.Availability > 1 {
		return Summary{}, errors.New("report availability is outside supported range")
	}
	if math.Abs(report.Availability-summary.Availability) > 0.00001 {
		return Summary{}, errors.New("report availability does not match per-second telemetry")
	}
	return summary, nil
}
