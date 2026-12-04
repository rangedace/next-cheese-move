export const dynamic = "force-dynamic";
let uploads = 0;

async function proxy(req: Request) {
  const url = new URL(req.url);
  const origin = req.headers.get("origin");
  if (origin && URL.parse(origin)?.host !== req.headers.get("host"))
    return new Response(null, { status: 403 });
  const target = new URL(process.env.BACKEND_URL || "http://backend:8000");
  target.pathname = url.pathname;
  target.search = url.search;
  const image =
    /\/(recognize|calibrate)$/.test(url.pathname) && req.method === "POST";
  const max = image
    ? Number(process.env.MAX_UPLOAD_SIZE_MB || 10) * 1048576
    : 8192;
  if (Number(req.headers.get("content-length")) > max)
    return Response.json(
      { detail: "Requête trop volumineuse" },
      { status: 413 },
    );
  if (image && uploads)
    return Response.json({ detail: "Import en cours" }, { status: 429 });
  if (image) uploads++;
  const reader = req.body?.getReader();
  let expired = false;
  const timer = setTimeout(() => {
    expired = true;
    reader?.cancel().catch(() => {});
  }, 25000);
  try {
    const chunks: Uint8Array[] = [];
    let size = 0;
    if (reader) {
      for (;;) {
        const { done, value } = await reader.read();
        if (expired)
          return Response.json(
            { detail: "Délai de réception dépassé" },
            { status: 408 },
          );
        if (done) break;
        size += value.length;
        if (size > max) {
          await reader.cancel();
          return Response.json(
            { detail: "Requête trop volumineuse" },
            { status: 413 },
          );
        }
        chunks.push(value);
      }
    }
    clearTimeout(timer);
    const resp = await fetch(target, {
      method: req.method,
      body: reader ? Buffer.concat(chunks) : undefined,
      headers: {
        "content-type": req.headers.get("content-type") || "application/json",
      },
      cache: "no-store",
      signal: req.signal,
    });
    return new Response(resp.body, {
      status: resp.status,
      headers: {
        "Content-Type": resp.headers.get("content-type") || "application/json",
        "Cache-Control": "no-store, no-transform",
        "X-Accel-Buffering": "no",
      },
    });
  } finally {
    clearTimeout(timer);
    if (image) uploads--;
  }
}
export { proxy as GET, proxy as POST, proxy as PUT, proxy as DELETE };
