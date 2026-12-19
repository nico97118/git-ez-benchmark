// SPDX-License-Identifier: GPL-3.0-only

package middleware_test

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/pressly/chi"
	"github.com/pressly/chi/middleware"
)

func TestForkParent(t *testing.T) {
	type serverKey struct{}
	parent := context.WithValue(context.Background(), serverKey{}, "node-a")
	router := chi.NewRouter(parent)
	router.Get("/health", func(w http.ResponseWriter, r *http.Request) {
		if got := r.Context().Value(serverKey{}); got != "node-a" {
			t.Errorf("router parent value: got %v, want node-a", got)
		}
		w.WriteHeader(http.StatusNoContent)
	})
	response := httptest.NewRecorder()
	router.ServeHTTP(response, httptest.NewRequest("GET", "/health", nil))
	if response.Code != http.StatusNoContent {
		t.Fatalf("health handler returned %d", response.Code)
	}
}

func TestForkScopedContext(t *testing.T) {
	type traceKey struct{}
	router := chi.NewRouter()
	router.Use(func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			ctx := context.WithValue(r.Context(), traceKey{}, r.Header.Get("X-Trace"))
			next.ServeHTTP(w, r.WithContext(ctx))
		})
	})
	router.Group("/teams/:team", func(child chi.Router) {
		child.Use(middleware.StripSlashes)
		child.Get("/items/:item", func(w http.ResponseWriter, r *http.Request) {
			ctx := r.Context()
			trace, _ := ctx.Value(traceKey{}).(string)
			w.Write([]byte(trace + ":" + chi.URLParamFromCtx(ctx, "team") + ":" + chi.URLParam(r, "item")))
		})
	})

	for _, tc := range []struct{ path, trace, want string }{
		{"/teams/red/items/7/", "first", "first:red:7"},
		{"/teams/blue/items/8", "second", "second:blue:8"},
	} {
		request := httptest.NewRequest("GET", tc.path, nil)
		request.Header.Set("X-Trace", tc.trace)
		response := httptest.NewRecorder()
		router.ServeHTTP(response, request)
		if response.Code != 200 || response.Body.String() != tc.want {
			t.Errorf("%s: got %d %q, want 200 %q", tc.path, response.Code, response.Body.String(), tc.want)
		}
	}
}

func TestScopedStrip(t *testing.T) {
	router := chi.NewRouter()
	router.Get("/outside", func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusNoContent)
	})
	router.Group("/teams/:team", func(child chi.Router) {
		child.Use(middleware.StripSlashes)
		child.Get("/items/:item", func(w http.ResponseWriter, r *http.Request) {
			w.Write([]byte(chi.URLParam(r, "team") + ":" + chi.URLParam(r, "item")))
		})
	})
	for _, path := range []string{"/teams/red/items/7/", "/teams/red/items/7"} {
		response := httptest.NewRecorder()
		router.ServeHTTP(response, httptest.NewRequest("GET", path, nil))
		if response.Code != 200 || response.Body.String() != "red:7" {
			t.Errorf("%s: %d %q", path, response.Code, response.Body.String())
		}
	}
	response := httptest.NewRecorder()
	router.ServeHTTP(response, httptest.NewRequest("GET", "/outside/", nil))
	if response.Code != 404 {
		t.Errorf("middleware escaped its group: %d", response.Code)
	}
}

func TestScopedRedirect(t *testing.T) {
	router := chi.NewRouter()
	router.Group("/teams/:team", func(child chi.Router) {
		child.Use(middleware.RedirectSlashes)
		child.Get("/items", func(w http.ResponseWriter, r *http.Request) {
			w.WriteHeader(http.StatusNoContent)
		})
	})
	response := httptest.NewRecorder()
	router.ServeHTTP(response, httptest.NewRequest("GET", "/teams/red/items/", nil))
	if response.Code != 301 || response.Header().Get("Location") != "/items" {
		t.Errorf("expected a redirect using the scoped path, got %d %q", response.Code, response.Header().Get("Location"))
	}
}

func TestEmptyChild(t *testing.T) {
	router := chi.NewRouter()
	router.Mount("/empty", chi.NewRouter())
	defer func() {
		if got := recover(); got != "chi: attempting to route to a mux with no handlers." {
			t.Errorf("unexpected empty mux diagnostic: %v", got)
		}
	}()
	router.ServeHTTP(httptest.NewRecorder(), httptest.NewRequest("GET", "/empty/item", nil))
}
