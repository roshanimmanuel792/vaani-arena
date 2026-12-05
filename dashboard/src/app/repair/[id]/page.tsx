import Link from "next/link";
import { loadRepair } from "@/lib/runs";

export const dynamic = "force-dynamic";

export default async function RepairPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const report = loadRepair(id);
  if (!report) {
    return (
      <div>
        <p><Link href={`/runs/${id}`}>← back</Link></p>
        <p>No repair report for this run.</p>
      </div>
    );
  }
  return (
    <div>
      <p><Link href={`/runs/${id}`}>← {id}</Link></p>
      <h1 style={{ fontWeight: 500 }}>Repair before / after</h1>
      <p>
        attempt {report.attempt} · {report.accepted ? "accepted" : "rejected"} · {report.reason}
      </p>
      <p>
        before <strong>{report.before_score ?? report.before_score_v1_subset ?? report.before_score_orig_subset}</strong>
        {" → "}
        after <strong>{report.after_score}</strong>
        {report.cumulative_gain_from_m2_subset != null && (
          <> · cumulative from M2 subset {report.cumulative_gain_from_m2_subset}</>
        )}
      </p>
      <p>history: <code>{report.history_path}</code></p>
      <h2 style={{ fontWeight: 500 }}>Rule rates</h2>
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr style={{ textAlign: "left", borderBottom: "1px solid #cfc4b2" }}>
            <th>rule</th><th>before</th><th>after</th>
          </tr>
        </thead>
        <tbody>
          {(report.rules_before_after || []).map((r: { rule_id: string; before: number | null; after: number | null }) => (
            <tr key={r.rule_id} style={{ borderBottom: "1px solid #eee6da" }}>
              <td>{r.rule_id}</td>
              <td>{r.before == null ? "—" : Number(r.before).toFixed(2)}</td>
              <td>{r.after == null ? "—" : Number(r.after).toFixed(2)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
