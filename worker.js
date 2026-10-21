/**
 * Cloudflare Worker: Static Assets + Dynamic Backend Reverse Proxy
 * - Serves frontend static assets from ./frontend
 * - Proxies /api/* requests to Render Python Backend (24/7)
 */

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    // 1. If it's an API request, proxy to Python Backend
    if (url.pathname.startsWith('/api/')) {
      // Handle CORS Preflight
      if (request.method === "OPTIONS") {
        return new Response(null, {
          headers: {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS, PUT, DELETE",
            "Access-Control-Allow-Headers": "*"
          }
        });
      }

      const backendBase = (env.BACKEND_API_URL || "https://truyencuatoi-api.onrender.com").replace(/\/+$/, '');
      const targetUrl = `${backendBase}${url.pathname}${url.search}`;

      const newHeaders = new Headers(request.headers);
      newHeaders.set("Host", new URL(backendBase).host);
      newHeaders.set("X-Forwarded-Host", url.host);
      newHeaders.set("X-Forwarded-Proto", "https");

      const init = {
        method: request.method,
        headers: newHeaders,
        redirect: "follow"
      };

      if (request.method !== "GET" && request.method !== "HEAD") {
        init.body = request.body;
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
          tip: "Vui lòng kiểm tra lại backend Render hoặc cấu hình biến BACKEND_API_URL."
        }), {
          status: 502,
          headers: { "Content-Type": "application/json" }
        });
      }
    }

    // 2. Otherwise serve static assets from ./frontend
    if (env.ASSETS && typeof env.ASSETS.fetch === "function") {
      return env.ASSETS.fetch(request);
    }

    return new Response("Not found", { status: 404 });
  }
};
