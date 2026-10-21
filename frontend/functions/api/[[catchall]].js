/**
 * Cloudflare Pages Function: Dynamic Edge Reverse Proxy
 * Proxies all /api/* requests to your Cloud Python 24/7 backend.
 * 
 * You can customize the backend URL in the Cloudflare Pages Dashboard:
 * Settings -> Environment Variables -> BACKEND_API_URL = https://your-backend.onrender.com
 */

export async function onRequest(context) {
  // Handle CORS Preflight
  if (context.request.method === "OPTIONS") {
    return new Response(null, {
      headers: {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS, PUT, DELETE",
        "Access-Control-Allow-Headers": "*"
      }
    });
  }

  const url = new URL(context.request.url);
  const backendBase = (context.env.BACKEND_API_URL || "https://truyencuatoi-api.onrender.com").replace(/\/+$/, '');
  const targetUrl = `${backendBase}${url.pathname}${url.search}`;

  const newHeaders = new Headers(context.request.headers);
  newHeaders.set("Host", new URL(backendBase).host);
  newHeaders.set("X-Forwarded-Host", url.host);
  newHeaders.set("X-Forwarded-Proto", "https");

  const init = {
    method: context.request.method,
    headers: newHeaders,
    redirect: "follow"
  };

  if (context.request.method !== "GET" && context.request.method !== "HEAD") {
    init.body = context.request.body;
  }

  try {
    const response = await fetch(targetUrl, init);
    const responseHeaders = new Headers(response.headers);
    responseHeaders.set("Access-Control-Allow-Origin", "*");
    responseHeaders.set("Access-Control-Allow-Methods", "GET, POST, OPTIONS, PUT, DELETE");
    responseHeaders.set("Access-Control-Allow-Headers", "*");

    return new Response(response.body, {
      status: response.status,
      statusText: response.statusText,
      headers: responseHeaders
    });
  } catch (err) {
    return new Response(JSON.stringify({
      error: "Cloud Backend Not Reachable",
      detail: err.message,
      targetUrl: targetUrl,
      tip: "Hãy đảm bảo backend Render/Koyeb của bạn đang hoạt động hoặc cấu hình lại BACKEND_API_URL trong Cloudflare Pages Settings."
    }), {
      status: 502,
      headers: { "Content-Type": "application/json" }
    });
  }
}
