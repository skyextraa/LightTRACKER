package main

import (
	"errors"
	"os"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"syscall"
	"unsafe"
)

var user = syscall.NewLazyDLL("user32.dll")
var gdi = syscall.NewLazyDLL("gdi32.dll")
var shell = syscall.NewLazyDLL("shell32.dll")

func call(d *syscall.LazyDLL, n string, a ...uintptr) uintptr {
	r, _, _ := d.NewProc(n).Call(a...)
	return r
}
func u(n string, a ...uintptr) uintptr { return call(user, n, a...) }
func text(s string) *uint16 {
	p, _ := syscall.UTF16PtrFromString(strings.ReplaceAll(s, "\x00", ""))
	return p
}
func ptr[T any](p *T) uintptr { return uintptr(unsafe.Pointer(p)) }

type wc struct {
	style                      uint32
	proc                       uintptr
	classExtra, winExtra       int32
	instance, icon, cursor, bg uintptr
	menu, name                 *uint16
}
type message struct {
	hwnd    uintptr
	id      uint32
	w, l    uintptr
	stamp   uint32
	x, y    int32
	private uint32
}

var win, instance, bg, font, large, mono, heading, details, list, search, region, result, caption uintptr
var fields [9]uintptr
var groups [3][]uintptr
var local Profile
var path string
var mode int
var seq int

type answer struct {
	n int
	r Result
}

var answers = make(chan answer, 4)

func send(h, msg, w, l uintptr) uintptr { return u("SendMessageW", h, msg, w, l) }
func set(h uintptr, s string)           { v := text(s); u("SetWindowTextW", h, ptr(v)); runtime.KeepAlive(v) }
func read(h uintptr) string {
	buf := make([]uint16, 128)
	u("GetWindowTextW", h, ptr(&buf[0]), 128)
	s := syscall.UTF16ToString(buf)
	return strings.TrimSpace(s)
}
func alert(s string, flags uintptr) uintptr {
	a, b := text(s), text("KawaiStats Lite")
	v := u("MessageBoxW", win, ptr(a), ptr(b), flags)
	runtime.KeepAlive(a)
	runtime.KeepAlive(b)
	return v
}
func control(page int, kind, s string, id, x, y, w, h, style int, f uintptr) uintptr {
	a, b := text(kind), text(s)
	v := u("CreateWindowExW", 0, ptr(a), ptr(b), uintptr(style)|0x50000000, uintptr(x), uintptr(y), uintptr(w), uintptr(h), win, uintptr(id), instance, 0)
	runtime.KeepAlive(a)
	runtime.KeepAlive(b)
	send(v, 0x30, f, 1)
	if page >= 0 {
		groups[page] = append(groups[page], v)
	}
	return v
}
func label(page int, s string, x, y, w, h int, f uintptr) uintptr {
	return control(page, "STATIC", s, 0, x, y, w, h, 0x80, f)
}
func button(page int, s string, id, x, y, w int) uintptr {
	return control(page, "BUTTON", s, id, x, y, w, 32, 0x10000, font)
}
func input(page, id, x, y, w int, numeric bool) uintptr {
	style := 0x810080
	if numeric {
		style |= 0x2000
	}
	h := control(page, "EDIT", "", id, x, y, w, 28, style, font)
	send(h, 0xc5, 40, 0)
	send(h, 0xd3, 3, 6+6<<16)
	return h
}
func add(h, msg uintptr, s string) { a := text(s); send(h, msg, 0, ptr(a)); runtime.KeepAlive(a) }
func combo(page, x, y, w int, names []string) uintptr {
	h := control(page, "COMBOBOX", "", 0, x, y, w, 180, 0x10003, font)
	for _, s := range names {
		add(h, 0x143, s)
	}
	send(h, 0x14e, 0, 0)
	return h
}
func makeFont(size, weight int, name string) uintptr {
	s := text(name)
	v := call(gdi, "CreateFontW", uintptr(-size), 0, 0, 0, uintptr(weight), 0, 0, 0, 1, 0, 0, 5, 0, ptr(s))
	runtime.KeepAlive(s)
	return v
}
func draw(r Result) {
	set(heading, r.Title)
	set(details, r.Summary)
	send(list, 0xb, 0, 0)
	send(list, 0x184, 0, 0)
	for _, line := range r.Rows {
		add(list, 0x180, line)
	}
	send(list, 0xb, 1, 0)
	u("InvalidateRect", list, 0, 1)
}
func request(fn func() Result) {
	seq++
	id := seq
	draw(Result{Title: "Connecting to KawaiStats…"})
	go func() { answers <- answer{id, fn()}; u("PostMessageW", win, 0x8001, 0, 0) }()
}
func logView() {
	games := local.Matches[local.Start:]
	r := report("Session", games)
	r.Summary = totals(games)
	if len(games) == 0 {
		r.Title = "Ready for your first completed match"
	}
	draw(r)
}
func change(page int) {
	mode = page
	seq++
	for i, group := range groups {
		show := uintptr(0)
		if i == page {
			show = 5
		}
		for _, h := range group {
			u("ShowWindow", h, show)
		}
	}
	switch page {
	case 0:
		set(caption, "01    /    PLAYER SEARCH")
		draw(Result{Title: "Find a player", Summary: "Enter Name#Tag above. Only opted-in profiles are visible."})
		u("SetFocus", search)
	case 1:
		set(caption, "02    /    REGIONAL RANKS")
		draw(Result{Title: "Choose a region", Summary: "Select a region and click Load ranks to fetch current standings."})
	case 2:
		set(caption, "03    /    LOCAL SESSION")
		logView()
		u("SetFocus", fields[0])
	}
}
func commit(p Profile) bool {
	if e := save(path, p); e != nil {
		alert("Could not save match log. "+e.Error(), 16)
		return false
	}
	local = p
	logView()
	return true
}
func record() {
	var values [7]int
	for i, h := range fields[1:8] {
		v, e := strconv.Atoi(read(h))
		if e != nil {
			alert("Fill in every count, including zeroes.", 48)
			return
		}
		values[i] = v
	}
	m := Match{read(fields[0]), read(result), values[0], values[1], values[2], values[3], values[4], values[5], values[6], nil}
	if raw := read(fields[8]); raw != "" {
		acs, e := strconv.Atoi(raw)
		if e != nil || acs > 10000 {
			alert("Enter an ACS value or leave it blank.", 48)
			return
		}
		m.ACS = acsValue(float64(acs))
	}
	if !m.valid() {
		alert("Check map, rounds, first kills and hit counts.", 48)
		return
	}
	p := local
	p.Matches = append(p.Matches, m)
	if len(p.Matches) > 10000 {
		p.Matches = p.Matches[1:]
		p.Start = max(0, p.Start-1)
	}
	if commit(p) {
		for _, h := range fields {
			set(h, "")
		}
		u("SetFocus", fields[0])
	}
}
func handle(id int) {
	switch id {
	case 10, 11, 12:
		change(id - 10)
	case 20:
		if mode == 0 {
			id := read(search)
			request(func() Result { return lookup(id) })
		}
	case 21:
		if mode == 1 {
			r := strings.ToLower(read(region))
			request(func() Result { return ladder(r) })
		}
	case 22:
		if mode == 2 {
			record()
		}
	case 23:
		if local.Start < len(local.Matches) && alert("Remove the last match?", 0x24) == 6 {
			p := local
			p.Matches = p.Matches[:len(p.Matches)-1]
			commit(p)
		}
	case 24:
		if alert("Start a fresh session? Saved games stay in History.", 0x24) == 6 {
			p := local
			p.Start = len(p.Matches)
			commit(p)
		}
	case 25:
		draw(report("Last 25 games", local.Matches))
	case 26:
		a, b := text("open"), text(site)
		call(shell, "ShellExecuteW", win, ptr(a), ptr(b), 0, 0, 1)
		runtime.KeepAlive(a)
		runtime.KeepAlive(b)
	case 27:
		demo := []Match{{"Haven", "Win", 19, 11, 4, 21, 3, 17, 58, acsValue(234)}, {"Bind", "Loss", 13, 16, 5, 20, 2, 10, 49, acsValue(172)}, {"Split", "Win", 23, 12, 6, 22, 5, 20, 64, acsValue(301)}}
		draw(report("Demo", demo))
	}
}
func proc(hwnd, msg, w, l uintptr) uintptr {
	switch msg {
	case 0x111:
		if w>>16 == 0 {
			handle(int(w & 65535))
		}
		return 0
	case 0x8001:
		a := <-answers
		if a.n == seq {
			draw(a.r)
		}
		return 0
	case 0x138:
		c := uintptr(0xeeeae8)
		if l == caption || l == heading {
			c = 0x80faba
		}
		call(gdi, "SetTextColor", w, c)
		call(gdi, "SetBkColor", w, 0x1c1513)
		return bg
	case 2:
		u("PostQuitMessage", 0)
		return 0
	}
	return u("DefWindowProcW", hwnd, msg, w, l)
}
func main() {
	runtime.LockOSThread()
	dir, e := os.UserConfigDir()
	if e != nil {
		return
	}
	path = filepath.Join(dir, "KawaiStatsLite", "matches.json")
	local, e = load(path)
	if errors.Is(e, os.ErrNotExist) {
		local = Profile{Name: "Local player"}
	} else if e != nil {
		alert("Cannot read "+path+". The original file has been preserved.", 16)
		return
	}
	instance = call(syscall.NewLazyDLL("kernel32.dll"), "GetModuleHandleW", 0)
	bg = call(gdi, "CreateSolidBrush", 0x1c1513)
	exe, _ := os.Executable()
	ico := text(filepath.Join(filepath.Dir(exe), "logo.ico"))
	icon := u("LoadImageW", 0, ptr(ico), 1, 32, 32, 16)
	runtime.KeepAlive(ico)
	cls := wc{proc: syscall.NewCallback(proc), instance: instance, icon: icon, cursor: u("LoadCursorW", 0, 32512), bg: bg, name: text("KawaiStatsLite")}
	if u("RegisterClassW", ptr(&cls)) == 0 {
		return
	}
	title := text("KawaiStats Lite")
	win = u("CreateWindowExW", 0x10000, ptr(cls.name), ptr(title), 0xca0000, 0x80000000, 0x80000000, 590, 580, 0, 0, instance, 0)
	runtime.KeepAlive(cls)
	runtime.KeepAlive(title)
	if win == 0 {
		return
	}
	font = makeFont(15, 500, "Segoe UI")
	large = makeFont(21, 700, "Segoe UI")
	mono = makeFont(15, 400, "Consolas")
	label(-1, "KawaiStats   /   LITE", 18, 13, 270, 30, large)
	caption = label(-1, "", 315, 18, 240, 25, font)
	for i, s := range []string{"Player search", "Leaderboard", "Session log"} {
		button(-1, s, 10+i, 18+i*181, 53, 174)
	}
	label(0, "RIOT ID     /     NAME#TAG", 18, 101, 358, 22, font)
	search = input(0, 31, 18, 128, 358, false)
	button(0, "Search", 20, 383, 126, 171)
	button(0, "Try demo", 27, 18, 178, 170)
	button(0, "Open full website", 26, 197, 178, 179)
	label(1, "REGION", 18, 101, 240, 22, font)
	region = combo(1, 18, 128, 240, []string{"AP", "EU", "NA", "KR", "BR", "LATAM"})
	button(1, "Load ranks", 21, 268, 126, 200)
	for i, s := range []string{"Map", "Kills", "Deaths", "Assists", "Rounds", "First kills", "Head hits", "All hits", "ACS (opt.)"} {
		x, y := 18+i%5*85, 94+i/5*58
		label(2, s, x, y, 81, 20, font)
		fields[i] = input(2, 40+i, x, y+22, 81, i > 0)
	}
	result = combo(2, 446, 116, 108, []string{"Win", "Loss", "Draw"})
	button(2, "Log game", 22, 446, 172, 108)
	heading = label(-1, "", 18, 223, 542, 29, large)
	details = label(-1, "", 18, 256, 542, 25, font)
	list = control(-1, "LISTBOX", "", 70, 18, 288, 536, 154, 0xa00100, mono)
	button(2, "Undo last", 23, 18, 448, 168)
	button(2, "New session", 24, 199, 448, 168)
	button(2, "History", 25, 380, 448, 174)
	label(-1, "* Provisional below 20 games.   FK = first kills.   HS = head hit rate.", 18, 496, 538, 24, font)
	change(0)
	u("ShowWindow", win, 5)
	u("SetFocus", search)
	var m message
	for int32(u("GetMessageW", ptr(&m), 0, 0, 0)) > 0 {
		if m.id == 0x100 && m.w == 13 && (m.hwnd == search || m.hwnd == region) {
			handle(20 + mode)
			continue
		}
		if u("IsDialogMessageW", win, ptr(&m)) == 0 {
			u("TranslateMessage", ptr(&m))
			u("DispatchMessageW", ptr(&m))
		}
	}
}
