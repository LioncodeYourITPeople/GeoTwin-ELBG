import { NextResponse } from "next/server";

import { getBackendUrl } from "@/lib/backend";

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

function isAllowedOpenPath(segments: string[]): boolean {
  return segments[0] === "map";
}

async function proxyOpenRequest(
  request: Request,
  context: RouteContext,
  method: "GET" | "HEAD",
): Promise<NextResponse> {
  const { path } = await context.params;
  if (!isAllowedOpenPath(path)) {
    return NextResponse.json({ error: "Not found" }, { status: 404 });
  }

  const requestUrl = new URL(request.url);
  const target = `${getBackendUrl()}/api/open/${path.join("/")}${requestUrl.search}`;

  const response = await fetch(target, {
    method,
    cache: "no-store",
  });

  const responseHeaders = new Headers();
  const contentType = response.headers.get("content-type");
  if (contentType) {
    responseHeaders.set("Content-Type", contentType);
  }
  const cacheControl = response.headers.get("cache-control");
  if (cacheControl) {
    responseHeaders.set("Cache-Control", cacheControl);
  }

  if (method === "HEAD" || response.status === 204) {
    return new NextResponse(null, {
      status: response.status,
      headers: responseHeaders,
    });
  }

  const payload = await response.arrayBuffer();
  return new NextResponse(payload, {
    status: response.status,
    headers: responseHeaders,
  });
}

export async function GET(request: Request, context: RouteContext) {
  return proxyOpenRequest(request, context, "GET");
}

export async function HEAD(request: Request, context: RouteContext) {
  return proxyOpenRequest(request, context, "HEAD");
}
