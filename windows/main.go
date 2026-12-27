// KawaiStats opens its hosted dashboard in a dedicated Edge window and exits.
package main

import (
	"os"
	"os/exec"
	"path/filepath"
)

func main() {
	const url = "https://kawaistats.vercel.app/?desktop=1"
	for _, name := range []string{"ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"} {
		root := os.Getenv(name)
		if root == "" || !filepath.IsAbs(root) {
			continue
		}
		edge := filepath.Join(root, "Microsoft", "Edge", "Application", "msedge.exe")
		if exec.Command(edge, "--app="+url, "--window-size=1040,800").Start() == nil {
			return
		}
	}
	exec.Command(filepath.Join(os.Getenv("SystemRoot"), "System32", "rundll32.exe"), "url.dll,FileProtocolHandler", url).Start()
}
