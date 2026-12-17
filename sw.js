/* Monetag is switched off. This worker removes itself from any browser that registered it earlier.
   The original Monetag file is saved in tools/monetag-sw.js.txt. */
self.addEventListener("install",function(){self.skipWaiting()});
self.addEventListener("activate",function(e){e.waitUntil(self.registration.unregister())});
