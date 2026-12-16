// Package telemetry validates and aggregates experiment samples.
package telemetry

import (
	"encoding/json"
	"errors"
	"fmt"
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
	SampleCount int     `json:"sample_count"`
	Offered     int     `json:"offered"`
	Accepted    int     `json:"accepted"`
	Dropped     int     `json:"dropped"`
	Availability float64 `json:"availability"`
	MeanLatencyMS float64 `json:"mean_latency_ms"`
}

func Decode(data []byte) ([]Sample, error) {
	var samples []Sample
	if err := json.Unmarshal(data, &samples); err != nil {
		return nil, fmt.Errorf("decode telemetry: %w", err)
	}
	if len(samples) == 0 {
		return nil, errors.New("telemetry must contain at least one sample")
	}
	for i, sample := range samples {
		if sample.Second < 0 || sample.Offered < 0 || sample.Accepted < 0 ||
			sample.Dropped < 0 || sample.Accepted+sample.Dropped != sample.Offered ||
			sample.Accepted > sample.Offered || math.IsNaN(sample.LatencyMS) ||
			math.IsInf(sample.LatencyMS, 0) || sample.LatencyMS < 0 {
			return nil, fmt.Errorf("sample %d violates telemetry invariants", i)
		}
		if i > 0 && sample.Second <= samples[i-1].Second {
			return nil, fmt.Errorf("sample seconds must be strictly increasing (index %d)", i)
		}
	}
	return samples, nil
}

func Aggregate(samples []Sample) (Summary, error) {
	if len(samples) == 0 {
		return Summary{}, errors.New("cannot aggregate empty telemetry")
	}
	var result Summary
	result.SampleCount = len(samples)
	latencyTotal := 0.0
	for _, sample := range samples {
		result.Offered += sample.Offered
		result.Accepted += sample.Accepted
		result.Dropped += sample.Dropped
		if sample.Accepted > 0 {
			latencyTotal += sample.LatencyMS * float64(sample.Accepted)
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
