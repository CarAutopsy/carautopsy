import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CarAutopsy — ownership cost calculator (shadow test)",
  description: "Financial analysis of vehicle ownership cost. Shadow test build: every calculation is a labelled user assumption.",
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
