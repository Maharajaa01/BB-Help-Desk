// OneSignal push worker, served at /OneSignalSDKWorker.js (site root).
//
// The OneSignal app is a "Typical Site" setup, so the page SDK ignores serviceWorkerPath in
// lib/push.ts and always installs this file at scope "/". Without it the registration 404s,
// no push token is ever created and phones never get notifications.
// It only handles push / notification clicks (no fetch handler), so pages are unaffected.
importScripts("https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.sw.js")
