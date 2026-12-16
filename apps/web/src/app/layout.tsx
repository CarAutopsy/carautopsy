import type { Metadata } from "next";
import { LanguageProvider } from "../components/LanguageProvider";
import { SiteFooter } from "../components/SiteFooter";
import { SiteHeader } from "../components/SiteHeader";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "CarAutopsy — Vehicle ownership cost analysis",
    template: "%s | CarAutopsy",
  },
  description:
    "Evidence-gated vehicle ownership-cost analysis for Austria: catalogue, comparison, personal and business calculators, fleet planning and printable reports.",
  applicationName: "CarAutopsy",
  icons: {
    icon: "/brand/logo_squircle_mint_org_v2_192px.png",
    apple: "/brand/logo_squircle_mint_org_v2_192px.png",
  },
  robots: { index: false, follow: false },
  openGraph: {
    title: "CarAutopsy — Vehicle ownership cost analysis",
    description: "Evidence-gated Austrian vehicle ownership-cost analysis and reporting.",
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
        <LanguageProvider>
          <SiteHeader />
          {children}
          <SiteFooter />
        </LanguageProvider>
      </body>
    </html>
  );
}
