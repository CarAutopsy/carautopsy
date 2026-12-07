import Image from "next/image";
import Link from "next/link";

export function SiteFooter() {
  return (
    <footer className="site-footer no-print">
      <div className="container footer-grid">
        <div className="footer-brand">
          <Image
            src="/brand/logo_squircle_gray_org_v2_512px.png"
            alt="CarAutopsy monochrome mark"
            width={40}
            height={40}
          />
          <div>
            <strong>CarAutopsy</strong>
            <p>Ownership cost analysis for Austria, built on evidence-gated data.</p>
          </div>
        </div>
        <nav aria-label="Footer navigation" className="footer-links">
          <Link href="/catalogue">Catalogue</Link>
          <Link href="/compare">Compare</Link>
          <Link href="/calculator/personal">Personal calculator</Link>
          <Link href="/calculator/business">Business calculator</Link>
          <Link href="/reports">Reports</Link>
        </nav>
        <div className="footer-legal">
          <p>Local preview. No public deployment, tracking or customer data collection.</p>
          <p>Figures are illustrative and are not financial, tax or legal advice.</p>
        </div>
      </div>
    </footer>
  );
}
