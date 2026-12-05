import fs from "fs";
import path from "path";
import Link from "next/link";
import { loadScorecard, RUNS_DIR } from "@/lib/runs";

export const dynamic = "force-dynamic";

export default async function RunPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const card = loadScorecard(id);
  const callDir = path.join(RUNS_DIR, id);
  const calls = fs
    .readdirSync(callDir)
    .filter((n) => fs.statSync(path.join(callDir, n)).isDirectory())
    .sort();
  const rules = card.rules || [];
  return (
    <div>
      <p><Link href="/">← runs</Link></p>
      <h1 style={{ fontWeight: 500, fontSize: "1.75rem" }}>{id}</h1>
      <p style={{ color: "#5a5348" }}>
        score {card.run_score ?? "—"} · {card.calls_scored ?? 0} scored
        {card.error_calls ? ` · ${card.error_calls} errors` : ""}
        {" · "}
        <Link href={`/repair/${id}`}>repair</Link>
      </p>
      <h2 style={{ fontWeight: 500 }}>Calls</h2>
      <ul style={{ listStyle: "none", padding: 0 }}>
        {calls.map((c) => (
          <li key={c} style={{ borderBottom: "1px solid #e2d8c8", padding: "0.65rem 0" }}>
            <Link href={`/runs/${id}/calls/${c}`} style={{ color: "#1a1a1a" }}>{c}</Link>
          </li>
        ))}
      </ul>
      <h2 style={{ fontWeight: 500 }}>Rules</h2>
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr style={{ textAlign: "left", borderBottom: "1px solid #cfc4b2" }}>
            <th>id</th><th>pass rate</th><th>applicable</th>
          </tr>
        </thead>
        <tbody>
          {rules.map((r: { rule_id: string; pass_rate: number | null; applicable: number }) => (
            <tr key={r.rule_id} style={{ borderBottom: "1px solid #eee6da" }}>
              <td>{r.rule_id}</td>
              <td>{r.pass_rate == null ? "—" : Number(r.pass_rate).toFixed(2)}</td>
              <td>{r.applicable}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
