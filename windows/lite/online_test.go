package main

import (
	"io"
	"net/http"
	"strings"
	"testing"
)

type fake func(*http.Request) (*http.Response, error)

func (f fake) RoundTrip(r *http.Request) (*http.Response, error) { return f(r) }
func TestOnline(t *testing.T) {
	old := client.Transport
	defer func() { client.Transport = old }()
	status := 200
	payload := `{"player":"Cloud Sky#AP","lookupOnly":true,"region":"ap"}`
	client.Transport = fake(func(r *http.Request) (*http.Response, error) {
		if r.URL.Host != "kawaistats.vercel.app" || r.URL.Scheme != "https" {
			t.Fatal("wrong server")
		}
		if r.URL.Path == "/profile" && r.URL.Query().Get("id") != "Cloud Sky#AP" {
			t.Fatal("encoding")
		}
		return &http.Response{StatusCode: status, Body: io.NopCloser(strings.NewReader(payload))}, nil
	})
	if !strings.Contains(lookup("Cloud Sky#AP").Title, "Cloud Sky") {
		t.Fatal("account")
	}
	payload = `{"act":"IV","rows":[{"name":"Test","place":1,"rr":838,"wins":44}]}`
	if !strings.Contains(ladder("ap").Rows[0], "838 RR") {
		t.Fatal("leaderboard")
	}
	status = 503
	if !strings.Contains(lookup("Cloud Sky#AP").Title, "not enabled") {
		t.Fatal("offline")
	}
}
