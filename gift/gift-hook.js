/* On the thank-you page after Stripe: if this browser just bought a gift, show the gift card link. */
(function(){
  var g=null; try{g=JSON.parse(localStorage.getItem('remeet_gift')||'null');}catch(e){}
  if(!g||Date.now()-g.at>6*3600*1000) return;
  var d=document.createElement('div');
  d.style.cssText='position:fixed;left:12px;right:12px;bottom:12px;z-index:99;background:#263329;color:#fff;border-radius:16px;padding:16px 18px;display:flex;gap:12px;align-items:center;justify-content:space-between;font:500 .95rem/1.35 "Instrument Sans",system-ui,sans-serif;box-shadow:0 12px 30px rgba(0,0,0,.25);max-width:620px;margin:0 auto';
  d.innerHTML='<span>Thank you! Your gift card for <b></b> is ready.</span><a href="/gift/card/" style="background:#f6f2ea;color:#1f2a23;border-radius:999px;padding:11px 16px;text-decoration:none;font-weight:600;white-space:nowrap">Open gift card &rarr;</a>';
  d.querySelector('b').textContent=g.to;
  document.body.appendChild(d);
})();
