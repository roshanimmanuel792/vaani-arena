import Link from "next/link";
import { listRuns } from "@/lib/runs";

export const dynamic = "force-dynamic";

export default function HomePage() {
  const runs = listRuns();
  return (
    <div>
      <h1 style={{ fontWeight: 500, fontSize: "2rem", marginBottom: "0.35rem" }}>Runs</h1>
      <p style={{ color: "#5a5348", marginTop: 0 }}>Scorecards from <code>runs/</code> on disk.</p>
      <ul style={{ listStyle: "none", padding: 0 }}>
        {runs.map((r) => (
          <li key={r.run_id} style={{ borderBottom: "1px solid #e2d8c8", padding: "0.85rem 0" }}>
            <Link href={`/runs/${r.run_id}`} style={{ color: "#1a1a1a", fontSize: "1.1rem" }}>
              {r.run_id}
            </Link>
            <div style={{ color: "#5a5348", fontSize: "0.95rem" }}>
              score {r.run_score ?? "—"} · {r.calls_scored} calls
              {r.has_repair ? " · repair report" : ""}
            </div>
          </li>
        ))}
        {runs.length === 0 && <li>No scorecards found. Run <code>arena run --n …</code> first.</li>}
      </ul>
    </div>
  );
}
