import type { ReactNode } from "react";
import Link from "next/link";

export const metadata = {
  title: "Vaani Arena",
  description: "Synthetic call scorecards and repair before/after",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body style={{ fontFamily: "Georgia, 'Times New Roman', serif", margin: 0, background: "#f7f3eb", color: "#1a1a1a" }}>
        <header style={{ padding: "1.25rem 2rem", borderBottom: "1px solid #d9d0c0" }}>
          <Link href="/" style={{ color: "inherit", textDecoration: "none", fontSize: "1.4rem", letterSpacing: "0.04em" }}>
            Vaani Arena
          </Link>
        </header>
        <main style={{ padding: "1.5rem 2rem 3rem", maxWidth: 960, margin: "0 auto" }}>{children}</main>
      </body>
    </html>
  );
}
