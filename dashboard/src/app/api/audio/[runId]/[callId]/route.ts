import fs from "fs";
import path from "path";
import { NextResponse } from "next/server";
import { RUNS_DIR } from "@/lib/runs";

export async function GET(
  _req: Request,
  { params }: { params: Promise<{ runId: string; callId: string }> },
) {
  const { runId, callId } = await params;
  const file = path.join(RUNS_DIR, runId, callId, "audio.wav");
  if (!fs.existsSync(file)) {
    return new NextResponse("not found", { status: 404 });
  }
  const stat = fs.statSync(file);
  const stream = fs.createReadStream(file);
  return new NextResponse(stream as unknown as BodyInit, {
    headers: {
      "Content-Type": "audio/wav",
      "Content-Length": String(stat.size),
      "Cache-Control": "no-store",
    },
  });
}
