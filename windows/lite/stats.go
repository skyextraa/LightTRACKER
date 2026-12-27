package main

import (
	"encoding/json"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"strings"
)

type Match struct {
	Map    string   `json:"map"`
	Result string   `json:"result"`
	K      int      `json:"kills"`
	D      int      `json:"deaths"`
	A      int      `json:"assists"`
	R      int      `json:"rounds"`
	F      int      `json:"firstKills"`
	H      int      `json:"headHits"`
	T      int      `json:"hits"`
	ACS    *float64 `json:"acs,omitempty"`
}
type Profile struct {
	Name    string  `json:"player"`
	Matches []Match `json:"matches"`
	Start   int     `json:"sessionStart"`
}

func (m Match) valid() bool {
	if m.ACS != nil && (*m.ACS < 0 || *m.ACS > 10000) {
		return false
	}
	for _, n := range []int{m.K, m.D, m.A, m.R, m.F, m.H, m.T} {
		if n < 0 || n > 9999 {
			return false
		}
	}
	return strings.TrimSpace(m.Map) != "" && len([]rune(m.Map)) <= 40 && m.R > 0 && m.F <= min(m.R, m.K) && m.H <= m.T && (m.Result == "Win" || m.Result == "Loss" || m.Result == "Draw")
}
func load(path string) (Profile, error) {
	var p Profile
	b, e := os.ReadFile(path)
	if e != nil {
		return p, e
	}
	if len(b) > 4<<20 || json.Unmarshal(b, &p) != nil || p.Name == "" || len(p.Matches) > 10000 || p.Start < 0 || p.Start > len(p.Matches) {
		return p, fmt.Errorf("Invalid profile")
	}
	for _, m := range p.Matches {
		if !m.valid() {
			return p, fmt.Errorf("Check the map, result, round and hit counts")
		}
	}
	return p, nil
}
func save(path string, p Profile) error {
	if e := os.MkdirAll(filepath.Dir(path), 0700); e != nil {
		return e
	}
	b, e := json.MarshalIndent(p, "", "  ")
	if e != nil {
		return e
	}
	file, e := os.CreateTemp(filepath.Dir(path), "kawai-*.tmp")
	if e != nil {
		return e
	}
	defer os.Remove(file.Name())
	_, e = file.Write(b)
	closeErr := file.Close()
	if e != nil {
		return e
	}
	if closeErr != nil {
		return closeErr
	}
	return os.Rename(file.Name(), path)
}
func ratio(x, y int) float64 { return float64(x) / float64(max(y, 1)) }
func aim(m Match) float64    { return min(100, 100*ratio(m.H, m.T)/.35) }
func first(m Match) float64  { return min(100, 500*ratio(m.F, m.R)) }
func combat(ms []Match) (float64, bool) {
	var points, rounds float64
	for _, m := range ms {
		if m.ACS == nil {
			return 0, false
		}
		points += *m.ACS * float64(m.R)
		rounds += float64(m.R)
	}
	if rounds == 0 {
		return 0, false
	}
	return points / rounds, true
}
func acsValue(n float64) *float64 { return &n }
func score(ms []Match) int {
	if len(ms) == 0 {
		return 0
	}
	var t Match
	var sum, sq float64
	for _, m := range ms {
		t.H += m.H
		t.T += m.T
		t.F += m.F
		t.R += m.R
		v := .6*aim(m) + .4*first(m)
		sum += v
		sq += v * v
	}
	n := float64(len(ms))
	sd := math.Sqrt(max(0, sq/n-(sum/n)*(sum/n)))
	if avg, ok := combat(ms); ok {
		return int(math.Round(.30*aim(t) + .20*first(t) + .20*max(0, 100-2*sd) + .30*min(100, avg/3)))
	}
	return int(math.Round(.45*aim(t) + .30*first(t) + .25*max(0, 100-2*sd)))
}
func totals(ms []Match) string {
	var w, k, d, h, t, f int
	for _, m := range ms {
		if m.Result == "Win" {
			w++
		}
		k += m.K
		d += m.D
		h += m.H
		t += m.T
		f += m.F
	}
	kd, hs := "—", "—"
	if d > 0 {
		kd = fmt.Sprintf("%.2f", ratio(k, d))
	}
	if t > 0 {
		hs = fmt.Sprintf("%.1f%%", 100*ratio(h, t))
	}
	return fmt.Sprintf("%d games    ·    %d wins    ·    %s K/D    ·    %s HS    ·    %d first kills", len(ms), w, kd, hs, f)
}
