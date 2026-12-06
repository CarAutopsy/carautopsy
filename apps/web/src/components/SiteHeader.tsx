import Image from "next/image";
import Link from "next/link";

const links = [
  ["/catalogue", "Catalogue"],
  ["/compare", "Compare"],
  ["/calculator/personal", "Personal"],
  ["/calculator/business", "Business"],
  ["/fleet", "Fleet"],
  ["/dashboard", "Dashboard"],
  ["/reports", "Reports"],
  ["/about", "About"],
  ["/contact", "Contact"],
] as const;

export function SiteHeader() {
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
          {links.map(([href, label]) => <Link key={href} href={href}>{label}</Link>)}
        </nav>
        <details className="mobile-nav">
          <summary>Menu</summary>
          <nav aria-label="Mobile navigation">
            {links.map(([href, label]) => <Link key={href} href={href}>{label}</Link>)}
          </nav>
        </details>
      </div>
    </header>
  );
}
