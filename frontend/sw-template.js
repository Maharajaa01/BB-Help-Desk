/**
 * BB Helpdesk service worker.
 *
 * Source of truth: frontend/sw-template.js. Built into bbhelp_desk/www/bbhelp_sw.js by
 * frontend/scripts/make-page.mjs, which stamps CACHE_VERSION and the PRECACHE list on every
 * build. Never edit www/bbhelp_sw.js by hand.
 *
 * Rules, most important first:
 *   1. Issue data is never cached. /api/, /private/, /files/ and anything that is not a
 *      static build asset go straight to the network, so confidential issues, photos and
 *      voice notes are never stored on the phone by this worker.
 *   2. Pages under /bbhelp are network-only (the page carries a session CSRF token).
 *      Offline, a small built-in notice is shown instead.
 *   3. Hashed build assets are precached and served cache-first; their names change
 *      whenever their content does, so the app opens instantly on a slow connection.
 *   4. A new worker waits until the user taps "Update", so nobody loses a half-written
 *      report to a background reload.
 *   5. Phone notifications: OneSignal's worker code is imported below (push, notification
 *      click). It adds no fetch handler, so rules 1-3 still decide every request. If the CDN
 *      can't be reached on first install the worker still installs, just without push.
 */

try {
	importScripts("https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.sw.js")
} catch (e) {
	console.warn("BB Helpdesk: push support unavailable", e)
}

const CACHE_VERSION = "__CACHE_VERSION__"
const PRECACHE = __PRECACHE__
const CACHE = `bbhelp-static-${CACHE_VERSION}`
const ASSET_PATH = "/assets/bbhelp_desk/bbhelp/"
const APP_SCOPE = "/bbhelp"

const OFFLINE_HTML = `<!doctype html>
<html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#FFFFFF"><title>Offline · BB Helpdesk</title>
<style>
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#F8FAFC;color:#0F172A;font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.c{max-width:22rem;padding:2rem;text-align:center}
img{width:4rem;height:4rem;border-radius:1rem;margin:0 auto 1.25rem;display:block}
h1{font-size:1.25rem;margin:0 0 .5rem}p{color:#64748B;margin:0 0 1.5rem}
button{min-height:3rem;padding:0 1.5rem;border:0;border-radius:.75rem;background:#2563EB;color:#fff;font:inherit;font-weight:600;cursor:pointer}
</style></head><body><main class="c"><img src="${ASSET_PATH}icons/icon-192.png" alt="">
<h1>You're offline</h1>
<p>BB Helpdesk needs a connection to send reports and show updates. Nothing has been lost.</p>
<button onclick="location.reload()">Try again</button></main></body></html>`

self.addEventListener("install", (event) => {
	event.waitUntil(
		caches
			.open(CACHE)
			.then((cache) => cache.addAll(PRECACHE))
			.catch(() => undefined),
	)
})

self.addEventListener("activate", (event) => {
	event.waitUntil(
		caches
			.keys()
			.then((keys) => Promise.all(keys.filter((k) => k.startsWith("bbhelp-") && k !== CACHE).map((k) => caches.delete(k))))
			.then(() => self.clients.claim()),
	)
})

self.addEventListener("message", (event) => {
	if (event.data && event.data.type === "SKIP_WAITING") self.skipWaiting()
})

self.addEventListener("fetch", (event) => {
	const req = event.request
	if (req.method !== "GET") return
	const url = new URL(req.url)
	if (url.origin !== self.location.origin) return

	// pages: network only, offline notice as fallback, never cached
	if (req.mode === "navigate" && (url.pathname === APP_SCOPE || url.pathname.startsWith(APP_SCOPE + "/"))) {
		event.respondWith(
			fetch(req).catch(
				() =>
					new Response(OFFLINE_HTML, {
						status: 503,
						headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" },
					}),
			),
		)
		return
	}

	// only our own static build output is ever cached
	if (!url.pathname.startsWith(ASSET_PATH)) return

	event.respondWith(
		caches.open(CACHE).then(async (cache) => {
			const key = url.pathname // manifest/icons carry ?v=<hash>; the path is the cache key
			const hit = await cache.match(key)
			const hashed = url.pathname.startsWith(ASSET_PATH + "assets/")
			if (hit && hashed) return hit
			const network = fetch(req)
				.then((res) => {
					if (res.ok && res.type === "basic") cache.put(key, res.clone())
					return res
				})
				.catch(() => hit || Response.error())
			return hit || network
		}),
	)
})
