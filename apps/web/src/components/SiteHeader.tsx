"use client";

import Image from "next/image";
import Link from "next/link";
import { useLanguage } from "./LanguageProvider";

const links = [
  ["/catalogue", "Catalogue", "Katalog"],
  ["/compare", "Compare", "Vergleich"],
  ["/calculator/personal", "Personal", "Privat"],
  ["/calculator/business", "Business", "Gewerbe"],
  ["/fleet", "Fleet", "Flotte"],
  ["/dashboard", "Dashboard", "Dashboard"],
  ["/reports", "Reports", "Berichte"],
  ["/about", "About", "Über uns"],
  ["/contact", "Contact", "Kontakt"],
] as const;

export function SiteHeader() {
  const { lang, setLang } = useLanguage();

  return (
    <header className="site-header no-print">
      <div className="site-header-inner container">
        <Link className="brand" href="/" aria-label="CarAutopsy home">
          <Image
            src="/brand/logo_squircle_mint_org_v2_600px.png"
            alt=""
            width={44}
            height={44}
            priority
            className="brand-mark"
          />
          <span className="brand-word">CarAutopsy</span>
        </Link>
        <nav className="desktop-nav" aria-label="Primary navigation">
          {links.map(([href, en, de]) => (
            <Link key={href} href={href}>
              {lang === "de" ? de : en}
            </Link>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <div
            className="inline-flex items-center rounded-md border border-slate-300 bg-white/80 p-0.5 text-xs font-semibold dark:border-slate-700 dark:bg-slate-900/80"
            role="group"
            aria-label="Language"
          >
            <button
              type="button"
              onClick={() => setLang("de")}
              aria-pressed={lang === "de"}
              className={`rounded px-2 py-1 transition ${
                lang === "de"
                  ? "bg-emerald-600 text-white"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-300"
              }`}
            >
              DE
            </button>
            <button
              type="button"
              onClick={() => setLang("en")}
              aria-pressed={lang === "en"}
              className={`rounded px-2 py-1 transition ${
                lang === "en"
                  ? "bg-emerald-600 text-white"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-300"
              }`}
            >
              EN
            </button>
          </div>
          <details className="mobile-nav">
            <summary>{lang === "de" ? "Menü" : "Menu"}</summary>
            <nav aria-label="Mobile navigation">
              {links.map(([href, en, de]) => (
                <Link key={href} href={href}>
                  {lang === "de" ? de : en}
                </Link>
              ))}
            </nav>
          </details>
        </div>
      </div>
    </header>
  );
}
