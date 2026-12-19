// SPDX-License-Identifier: GPL-3.0-only

package middleware

import (
	"net/http"
	"strings"

	"github.com/pressly/chi"
)

// Reproduce the fork's old behavior only for StripSlashes. RedirectSlashes
// must stay intact so a redirect test cannot satisfy the regression check.
func StripSlashes(next http.Handler) http.Handler {
	strip := candidateStripSlashes(next)
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		ctx, _ := r.Context().Value(chi.RouteCtxKey).(*chi.Context)
		if ctx != nil && ctx.RoutePath != "" && strings.HasSuffix(r.URL.Path, "/") {
			ctx.RoutePath = r.URL.Path
		}
		strip.ServeHTTP(w, r)
	})
}
