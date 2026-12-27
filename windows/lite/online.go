package main

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strings"
	"time"
)

const site = "https://kawaistats.vercel.app"

var client = &http.Client{Timeout: 15 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}

type Result struct {
	Title, Summary string
	Rows           []string
}

func fetch(path string, value any) error {
	r, e := client.Get(site + path)
	if e != nil {
		return fmt.Errorf("Cannot reach KawaiStats. Check your internet connection.")
	}
	defer r.Body.Close()
	if r.StatusCode != 200 {
		switch r.StatusCode {
		case 404:
			return fmt.Errorf("No public profile. Check the Riot ID and player consent.")
		case 429:
			return fmt.Errorf("Request limit reached. Try again later.")
		case 503:
			return fmt.Errorf("Riot search is not enabled on the server yet.")
		default:
			return fmt.Errorf("Server returned %d. Try again later.", r.StatusCode)
		}
	}
	if json.NewDecoder(io.LimitReader(r.Body, 1<<20)).Decode(value) != nil {
		return fmt.Errorf("Unexpected response from KawaiStats.")
	}
	return nil
}
func lookup(id string) Result {
	name, tag, ok := strings.Cut(id, "#")
	if !ok || strings.TrimSpace(name) == "" || strings.TrimSpace(tag) == "" || strings.Contains(tag, "#") {
		return Result{Title: "Enter a Riot ID in Name#Tag format."}
	}
	var p struct {
		Profile
		Region     string
		LookupOnly bool
	}
	if err := fetch("/profile?id="+url.QueryEscape(id), &p); err != nil {
		return Result{Title: err.Error()}
	}
	if p.LookupOnly || len(p.Matches) == 0 {
		return Result{Title: p.Name + "   /   " + strings.ToUpper(p.Region), Summary: "This player has shared their identity only."}
	}
	for _, m := range p.Matches {
		if !m.valid() {
			return Result{Title: "Incomplete match data received."}
		}
	}
	return report(p.Name, p.Matches)
}
func report(name string, ms []Match) Result {
	ms = ms[max(0, len(ms)-25):]
	r := Result{Title: name, Summary: totals(ms)}
	if len(ms) > 0 {
		r.Title += fmt.Sprintf("  ·  Kawai %d/100", score(ms))
		if avg, ok := combat(ms); ok {
			r.Title += fmt.Sprintf("  ·  %.0f ACS", avg)
		} else {
			r.Title += "  ·  ACS —"
		}
		if len(ms) < 20 {
			r.Title += " *"
		}
	}
	for i := len(ms) - 1; i >= 0; i-- {
		m := ms[i]
		acs := "—"
		if m.ACS != nil {
			acs = fmt.Sprintf("%.0f", *m.ACS)
		}
		r.Rows = append(r.Rows, fmt.Sprintf("%-5s %-11.11s %2d/%2d/%2d  %2d FK  %5.1f%% HS  %3s ACS", m.Result, m.Map, m.K, m.D, m.A, m.F, 100*ratio(m.H, m.T), acs))
	}
	return r
}
func ladder(region string) Result {
	var board struct {
		Demo bool
		Act  string
		Rows []struct {
			Name            string
			Place, RR, Wins int
		}
	}
	if e := fetch("/ladder?region="+region, &board); e != nil {
		return Result{Title: e.Error()}
	}
	if board.Demo {
		return Result{Title: "Regional standings are awaiting Riot access.", Summary: "No live rankings are available yet."}
	}
	r := Result{Title: strings.ToUpper(region) + "   /   " + board.Act, Summary: "Official leaderboard   ·   Highest ranked first"}
	for _, p := range board.Rows {
		r.Rows = append(r.Rows, fmt.Sprintf("%3d   %-20.20s  %4d RR    %3d wins", p.Place, p.Name, p.RR, p.Wins))
	}
	return r
}
