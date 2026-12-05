import fs from "fs";
import path from "path";
import Link from "next/link";
import { loadTranscript, redact, RUNS_DIR } from "@/lib/runs";

export const dynamic = "force-dynamic";

type Turn = { speaker?: string; text?: string; start_ms?: number; t_start?: number };

export default async function CallPage({
  params,
}: {
  params: Promise<{ id: string; callId: string }>;
}) {
  const { id, callId } = await params;
  const tr = loadTranscript(id, callId);
  const turns: Turn[] = tr.turns || tr || [];
  const wav = path.join(RUNS_DIR, id, callId, "audio.wav");
  const hasAudio = fs.existsSync(wav);
  return (
    <div>
      <p><Link href={`/runs/${id}`}>← {id}</Link></p>
      <h1 style={{ fontWeight: 500, fontSize: "1.5rem" }}>{callId}</h1>
      {hasAudio ? (
        <audio controls src={`/api/audio/${id}/${callId}`} style={{ width: "100%", margin: "1rem 0" }} />
      ) : (
        <p style={{ color: "#5a5348" }}>No audio.wav for this call.</p>
      )}
      <ol style={{ paddingLeft: "1.25rem" }}>
        {turns.map((t, i) => (
          <li key={i} style={{ marginBottom: "0.75rem" }}>
            <div style={{ color: "#5a5348", fontSize: "0.85rem" }}>
              {t.speaker || "?"}
              {t.start_ms != null ? ` · ${t.start_ms} ms` : ""}
              {t.t_start != null && t.start_ms == null ? ` · ${t.t_start}` : ""}
            </div>
            <div>{redact(String(t.text || ""))}</div>
          </li>
        ))}
      </ol>
    </div>
  );
}
