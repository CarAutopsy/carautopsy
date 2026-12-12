import type { Metadata } from "next";
// Self-hosted fonts (bundled with the app): no request to a third-party font CDN, works offline.
import "@fontsource/fredoka/500.css";
import "@fontsource/fredoka/600.css";
import "@fontsource/space-grotesk/400.css";
import "@fontsource/space-grotesk/500.css";
import "@fontsource/space-grotesk/700.css";
import "@fontsource/jetbrains-mono/500.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "CarAutopsy — ownership cost calculator (shadow test)",
  description: "Financial analysis of vehicle ownership cost. Shadow test build: every calculation is a labelled user assumption.",
  robots: { index: false, follow: false },
};

// Set the theme before first paint so the page never flashes the wrong colours.
const THEME_BOOT = `try{var t=localStorage.getItem("ca-theme");if(["dark","light","mint","office"].indexOf(t)<0)t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";document.documentElement.dataset.theme=t}catch(e){document.documentElement.dataset.theme="dark"}`;

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        {/* biome-ignore lint/security/noDangerouslySetInnerHtml: THEME_BOOT is a fixed string constant above, no user or data input */}
        <script dangerouslySetInnerHTML={{ __html: THEME_BOOT }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
