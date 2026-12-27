package main

import (
	"path/filepath"
	"testing"
)

func TestStats(t *testing.T) {
	m := Match{"Ascent", "Win", 22, 10, 4, 20, 4, 35, 100, nil}
	if !m.valid() || score([]Match{m}) != 100 {
		t.Fatal(m)
	}
	p := Profile{"Test", []Match{m, m}, 1}
	path := filepath.Join(t.TempDir(), "history.json")
	if save(path, p) != nil {
		t.Fatal("save")
	}
	q, e := load(path)
	if e != nil || q.Matches[1] != m || q.Start != 1 {
		t.Fatal(q, e)
	}
	m.F = 21
	if m.valid() {
		t.Fatal("bad count")
	}
	m.F = 0
	m.H = 0
	if score([]Match{m}) != 25 || score([]Match{m, q.Matches[0]}) != 38 {
		t.Fatal("score")
	}
}

func TestACS(t *testing.T) {
	m := Match{"Bind", "Win", 22, 10, 4, 20, 4, 35, 100, acsValue(0)}
	if score([]Match{m}) != 70 {
		t.Fatal("zero ACS")
	}
	n := m
	n.R = 10
	n.ACS = acsValue(300)
	if v, _ := combat([]Match{n, m}); v != 100 {
		t.Fatal(v)
	}
	n.ACS = nil
	if score([]Match{m, n}) != 100 {
		t.Fatal("missing ACS")
	}
}
