// Kill switch for the service worker older Observer builds installed:
// browsers re-fetch this file, so replacing it removes the old worker
// and its caches even on clients that still load the cached app.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => {
    event.waitUntil((async () => {
        for (const key of await caches.keys()) {
            await caches.delete(key);
        }
        await self.registration.unregister();
        for (const client of await self.clients.matchAll({ type: "window" })) {
            client.navigate(client.url);
        }
    })());
});
