import { NextResponse } from "next/server";

import { proxyBackendRequest } from "@/lib/backend";
import { getCurrentUser } from "@/lib/session";

/** ML dataset builds and training jobs can run longer than the default proxy timeout. */
export const maxDuration = 3600;

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

const METHODS_WITH_BODY = new Set(["POST", "PUT", "PATCH"]);

async function handleProxy(
  request: Request,
  context: RouteContext,
  method: string,
): Promise<NextResponse> {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const { path } = await context.params;
  const backendPath = `/${path.join("/")}`;
  const requestUrl = new URL(request.url);
  const targetPath = `${backendPath}${requestUrl.search}`;

  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) {
    headers.set("Content-Type", contentType);
  }

  let body: ArrayBuffer | undefined;
  if (METHODS_WITH_BODY.has(method)) {
    body = await request.arrayBuffer();
  }

  try {
    const response = await proxyBackendRequest(targetPath, {
      method,
      headers,
      body,
    });

    const responseHeaders = new Headers();
    const responseType = response.headers.get("content-type");
    if (responseType) {
      responseHeaders.set("Content-Type", responseType);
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
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Backend proxy failed";
    return NextResponse.json({ error: message }, { status: 502 });
  }
}

export async function GET(request: Request, context: RouteContext) {
  return handleProxy(request, context, "GET");
}

export async function POST(request: Request, context: RouteContext) {
  return handleProxy(request, context, "POST");
}

export async function PUT(request: Request, context: RouteContext) {
  return handleProxy(request, context, "PUT");
}

export async function PATCH(request: Request, context: RouteContext) {
  return handleProxy(request, context, "PATCH");
}

export async function DELETE(request: Request, context: RouteContext) {
  return handleProxy(request, context, "DELETE");
}

export async function HEAD(request: Request, context: RouteContext) {
  return handleProxy(request, context, "HEAD");
}
