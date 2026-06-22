import { NextResponse } from "next/server";

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

function geoserverBaseUrl(): string {
  return (
    process.env.GEOSERVER_URL ??
    process.env.NEXT_PUBLIC_GEOSERVER_URL ??
    "http://127.0.0.1:8081"
  ).replace(/\/$/, "");
}

async function proxyGeoserver(
  request: Request,
  context: RouteContext,
): Promise<NextResponse> {
  const { path } = await context.params;
  const requestUrl = new URL(request.url);
  const target = new URL(
    `${geoserverBaseUrl()}/geoserver/${path.join("/")}`,
  );
  target.search = requestUrl.search;

  try {
    const response = await fetch(target, {
      method: request.method,
      headers: {
        Accept: request.headers.get("accept") ?? "*/*",
      },
      cache: "no-store",
    });

    const responseHeaders = new Headers();
    const contentType = response.headers.get("content-type");
    if (contentType) {
      responseHeaders.set("Content-Type", contentType);
    }
    responseHeaders.set("Cache-Control", "public, max-age=300");

    return new NextResponse(await response.arrayBuffer(), {
      status: response.status,
      headers: responseHeaders,
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "GeoServer proxy failed";
    return NextResponse.json({ error: message }, { status: 502 });
  }
}

export async function GET(
  request: Request,
  context: RouteContext,
): Promise<NextResponse> {
  return proxyGeoserver(request, context);
}

export async function HEAD(
  request: Request,
  context: RouteContext,
): Promise<NextResponse> {
  return proxyGeoserver(request, context);
}
