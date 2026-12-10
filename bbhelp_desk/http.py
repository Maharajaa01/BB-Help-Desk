"""Response headers for the BB Helpdesk app.

Issue data must never sit in a shared or browser HTTP cache, so every helpdesk API response
and the session-bound /bbhelp page are private + no-store. The service worker script is
revalidated on every load so new builds roll out promptly.
"""

API_PREFIX = "/api/method/bbhelp_desk."


def after_request(response, request):
	path = request.path or ""
	if path.startswith(API_PREFIX) or path == "/bbhelp" or path.startswith("/bbhelp/"):
		response.headers["Cache-Control"] = "private, no-store, max-age=0"
		response.headers["Pragma"] = "no-cache"
		response.headers["X-Content-Type-Options"] = "nosniff"
	elif path == "/bbhelp_sw.js":
		response.headers["Cache-Control"] = "no-cache, max-age=0"
	return response
