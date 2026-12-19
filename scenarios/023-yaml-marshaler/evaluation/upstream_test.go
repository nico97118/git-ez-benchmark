package upstream

import (
	"math"
	"strings"
	"testing"
	"time"

	"gopkg.in/yaml.v2"
)

// validate.py appends the upstream test data and inline struct types.
func TestMarshalTable(t *testing.T) {
	hasNil := false
	for i, item := range marshalTests {
		got, err := yaml.Marshal(item.value)
		if err != nil || string(got) != item.data {
			t.Errorf("case %d: got %q, %v, want %q", i, got, err, item.data)
		}
		if item.value == nil && item.data == "null\n" {
			hasNil = true
		}
	}
	if !hasNil {
		t.Fatal("missing top-level nil regression")
	}
}
