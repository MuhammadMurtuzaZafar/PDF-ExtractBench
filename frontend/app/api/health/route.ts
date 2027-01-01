import { API_URL } from "@/lib/api";

export const dynamic = "force-dynamic";

/** Health of this frontend, and whether it can reach the backend. */
export async function GET() {
  let backend: unknown;
  try {
    const response = await fetch(`${process.env.API_INTERNAL_URL ?? API_URL}/api/v1/health`, {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    backend = await response.json();
  } catch {
    backend = { status: "unreachable" };
  }
  return Response.json({ frontend: "ok", backend });
}
