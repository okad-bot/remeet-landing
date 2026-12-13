/* GA4 funnel events, sent next to the Meta Pixel and Clarity.
   No-op on any page without the gtag snippet, so it is always safe to call. */
window.ga4 = function (name, params) {
  try { if (typeof window.gtag === 'function') window.gtag('event', name, params || {}); } catch (e) {}
};

/* Meta Pixel. Paste the Pixel ID from Events Manager below; while it is empty, nothing loads. */
(function () {
  var PIXEL_ID = '1116743401231570';
  if (!PIXEL_ID) { window.fbq = window.fbq || function () {}; return; }
  !function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?
  n.callMethod.apply(n,arguments):n.queue.push(arguments)};if(!f._fbq)f._fbq=n;
  n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;
  t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,
  document,'script','https://connect.facebook.net/en_US/fbevents.js');
  fbq('init', PIXEL_ID);
  fbq('track', 'PageView');
})();
