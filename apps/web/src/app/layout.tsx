import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "CarAutopsy — True Cost of Ownership",
    template: "%s | CarAutopsy",
  },
  description:
    "Offline, evidence-gated vehicle ownership-cost analysis for Austria. Adjust assumptions locally; nothing is published.",
  applicationName: "CarAutopsy",
  robots: { index: false, follow: false },
  openGraph: {
    title: "CarAutopsy — True Cost of Ownership",
    description: "Evidence-gated offline vehicle ownership-cost explorer.",
    type: "website",
  },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-emerald-600 focus:px-3 focus:py-2 focus:text-white"
        >
          Skip to main content
        </a>
        {children}
      </body>
    </html>
  );
}
