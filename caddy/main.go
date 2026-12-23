// The Caddy web server with its standard modules, built here instead of taken from the official
// image, so a security fix in Go or in a Go module does not have to wait for a Caddy release.
package main

import (
	caddycmd "github.com/caddyserver/caddy/v2/cmd"

	_ "github.com/caddyserver/caddy/v2/modules/standard"
)

func main() {
	caddycmd.Main()
}
