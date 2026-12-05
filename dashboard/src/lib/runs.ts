import fs from "fs";
import path from "path";

export const RUNS_DIR = path.resolve(process.cwd(), "..", "runs");

export type RunSummary = {
  run_id: string;
  run_score: number | null;
  calls_scored: number;
  created_at?: number;
  has_repair: boolean;
};

function readJson(file: string) {
  return JSON.parse(fs.readFileSync(file, "utf8"));
}

export function listRuns(): RunSummary[] {
  if (!fs.existsSync(RUNS_DIR)) return [];
  const out: RunSummary[] = [];
  for (const name of fs.readdirSync(RUNS_DIR)) {
    const dir = path.join(RUNS_DIR, name);
    if (!fs.statSync(dir).isDirectory()) continue;
    const scorePath = path.join(dir, "scorecard.json");
    const runPath = path.join(dir, "run.json");
    if (!fs.existsSync(scorePath)) continue;
    const card = readJson(scorePath);
    const run = fs.existsSync(runPath) ? readJson(runPath) : {};
    out.push({
      run_id: card.run_id || name,
      run_score: card.run_score ?? null,
      calls_scored: card.calls_scored ?? 0,
      created_at: run.created_at,
      has_repair: ["repair_report.json", "repair_report_v2.json", "repair_report_v3.json",
        "repair_report_v4.json", "repair_report_v5.json"].some((f) =>
        fs.existsSync(path.join(dir, f))),
    });
  }
  return out.sort((a, b) => (b.created_at || 0) - (a.created_at || 0));
}

export function loadScorecard(runId: string) {
  return readJson(path.join(RUNS_DIR, runId, "scorecard.json"));
}

export function loadTranscript(runId: string, callId: string) {
  return readJson(path.join(RUNS_DIR, runId, callId, "transcript.json"));
}

export function loadRepair(runId: string) {
  const names = [
    "repair_report.json",
    "repair_report_v2.json",
    "repair_report_v3.json",
    "repair_report_v4.json",
    "repair_report_v5.json",
  ];
  let fallback: unknown = null;
  for (const name of names) {
    const p = path.join(RUNS_DIR, runId, name);
    if (!fs.existsSync(p)) continue;
    const report = readJson(p);
    if (report?.accepted) return report;
    if (fallback == null) fallback = report;
  }
  return fallback;
}

function luhnOk(digits: string): boolean {
  if (!/^\d{13,19}$/.test(digits)) return false;
  let total = 0;
  for (let i = 0; i < digits.length; i++) {
    let n = Number(digits[digits.length - 1 - i]);
    if (i % 2 === 1) {
      n *= 2;
      if (n > 9) n -= 9;
    }
    total += n;
  }
  return total % 10 === 0;
}

/** Mirror of arena.compliance.redact for display — keep in sync for demo. */
export function redact(text: string): string {
  let t = text;
  t = t.replace(/(?<!\d)(\d[\d\s-]{11,22}\d)(?!\d)/g, (m) =>
    luhnOk(m.replace(/\D/g, "")) ? "[CARD]" : m,
  );
  t = t.replace(/\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b/g, "[AADHAAR]");
  t = t.replace(/\b[A-Z]{5}\d{4}[A-Z]\b/g, "[PAN]");
  t = t.replace(/(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)/g, "[MOBILE]");
  t = t.replace(/(?:OTP|otp)(?:\W+\w+){0,5}\W+(\d{4,8})\b/gi, "[OTP]");
  return t;
}
