package probes

import (
	"errors"
	"testing"

	"gopkg.in/yaml.v2"
)

type custom struct {
	value interface{}
	err   error
	calls int
}

func (c *custom) MarshalYAML() (interface{}, error) {
	c.calls++
	return c.value, c.err
}

func expect(t *testing.T, value interface{}, want string) {
	t.Helper()
	// A panic in one probe must not prevent the next test from running.
	defer func() {
		if failure := recover(); failure != nil {
			t.Fatalf("Marshal(%T) panicked: %v", value, failure)
		}
	}()
	got, err := yaml.Marshal(value)
	if err != nil || string(got) != want {
		t.Fatalf("got %q, %v, want %q", got, err, want)
	}
}

func TestReplacement(t *testing.T) {
	c := &custom{value: "hello"}
	expect(t, c, "hello\n")
	expect(t, struct{ Item *custom }{c}, "item: hello\n")
	if c.calls != 2 {
		t.Fatalf("expected one callback per value, got %d", c.calls)
	}
}

func TestNilReplacement(t *testing.T) {
	c := &custom{}
	expect(t, c, "null\n")
	expect(t, []*custom{c}, "- null\n")
}

func TestMarshalerError(t *testing.T) {
	sentinel := errors.New("cannot serialize")
	for _, value := range []interface{}{nil, "ignore me"} {
		c := &custom{value: value, err: sentinel}
		for _, input := range []interface{}{c, struct{ Item *custom }{c}} {
			if _, err := yaml.Marshal(input); err != sentinel {
				t.Fatalf("replacement %v: got %v, want the original error", value, err)
			}
		}
	}
}

func TestOrderedMap(t *testing.T) {
	value := yaml.MapSlice{{Key: "z", Value: nil}, {Key: "a", Value: &custom{value: "你好"}}}
	expect(t, value, "z: null\na: 你好\n")
}

func TestNilDocument(t *testing.T) {
	expect(t, nil, "null\n")
	var ptr *int
	expect(t, ptr, "null\n")
	expect(t, false, "false\n")
	expect(t, 0, "0\n")
}
