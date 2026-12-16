package telemetry

import (
	"strings"
	"testing"
)

func TestDecodeAndAggregate(t *testing.T) {
	input := `[{"second":0,"offered":10,"accepted":8,"dropped":2,"latency_ms":20},{"second":1,"offered":10,"accepted":10,"dropped":0,"latency_ms":30}]`
	samples, err := Decode([]byte(input))
	if err != nil {
		t.Fatal(err)
	}
	got, err := Aggregate(samples)
	if err != nil {
		t.Fatal(err)
	}
	if got.Offered != 20 || got.Accepted != 18 || got.Dropped != 2 {
		t.Fatalf("unexpected totals: %+v", got)
	}
	if got.Availability < 0.899 || got.Availability > 0.901 {
		t.Fatalf("availability: %f", got.Availability)
	}
	if got.MeanLatencyMS < 25.5 || got.MeanLatencyMS > 25.6 {
		t.Fatalf("latency: %f", got.MeanLatencyMS)
	}
}

func TestRejectsInconsistentCounts(t *testing.T) {
	_, err := Decode([]byte(`[{"second":0,"offered":10,"accepted":8,"dropped":1,"latency_ms":1}]`))
	if err == nil {
		t.Fatal("expected invariant error")
	}
}

func TestRejectsOutOfOrderSamples(t *testing.T) {
	_, err := Decode([]byte(`[{"second":2,"offered":1,"accepted":1,"dropped":0,"latency_ms":1},{"second":1,"offered":1,"accepted":1,"dropped":0,"latency_ms":1}]`))
	if err == nil {
		t.Fatal("expected ordering error")
	}
}

func TestRejectsMalformedJSON(t *testing.T) {
	_, err := Decode([]byte(strings.TrimSpace("[{")))
	if err == nil {
		t.Fatal("expected JSON error")
	}
}

func TestRejectsMissingAndUnknownFields(t *testing.T) {
	_, err := Decode([]byte(`[{"second":0,"offered":1,"accepted":1,"dropped":0}]`))
	if err == nil {
		t.Fatal("expected missing field error")
	}
	_, err = Decode([]byte(`[{"second":0,"offered":1,"accepted":1,"dropped":0,"latency_ms":1,"extra":true}]`))
	if err == nil {
		t.Fatal("expected unknown field error")
	}
}

func TestRejectsTrailingJSON(t *testing.T) {
	_, err := Decode([]byte(`[{"second":0,"offered":1,"accepted":1,"dropped":0,"latency_ms":1}] {}`))
	if err == nil {
		t.Fatal("expected trailing JSON error")
	}
}

func TestDecodeReportChecksEnvelopeTotals(t *testing.T) {
	input := `{"schema_version":1,"total_offered":20,"total_accepted":18,"total_dropped":2,"availability":0.9,"samples":[{"second":0,"offered":10,"accepted":8,"dropped":2,"latency_ms":20},{"second":1,"offered":10,"accepted":10,"dropped":0,"latency_ms":30}]}`
	got, err := DecodeReport([]byte(input))
	if err != nil {
		t.Fatal(err)
	}
	if got.Offered != 20 || got.Accepted != 18 || got.Dropped != 2 {
		t.Fatalf("unexpected summary: %+v", got)
	}
}

func TestDecodeReportRejectsMismatchedEnvelope(t *testing.T) {
	input := `{"schema_version":1,"total_offered":21,"total_accepted":18,"total_dropped":3,"availability":0.9,"samples":[{"second":0,"offered":10,"accepted":8,"dropped":2,"latency_ms":20},{"second":1,"offered":10,"accepted":10,"dropped":0,"latency_ms":30}]}`
	if _, err := DecodeReport([]byte(input)); err == nil {
		t.Fatal("expected envelope mismatch")
	}
}

func TestDecodeReportRejectsUnsupportedSchema(t *testing.T) {
	if _, err := DecodeReport([]byte(`{"schema_version":9}`)); err == nil {
		t.Fatal("expected unsupported schema error")
	}
}
