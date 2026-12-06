import { Notice } from "../../components/Ui";

export const metadata = { title: "Contact" };

export default function ContactPage() {
  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Contact</p>
        <h1>Talk to CarAutopsy.</h1>
        <p className="muted">For launch, data-rights, partnership or ownership-analysis questions.</p>
      </header>
      <Notice tone="warning">This local preview does not send messages or collect personal data. The mailbox below is a launch placeholder and must be confirmed by the owner before public use.</Notice>
      <div className="two-column">
        <section className="card">
          <h2>Email</h2>
          <p><a className="text-link" href="mailto:hello@carautopsy.com">hello@carautopsy.com</a></p>
          <p className="muted small">Placeholder address — owner confirmation required before public launch.</p>
        </section>
        <section className="card">
          <h2>Data and rights</h2>
          <p>Vehicle imagery remains rights-pending and is not published in this local build. Evidence questions should reference the vehicle variant ID shown in the catalogue.</p>
        </section>
      </div>
      <section className="card">
        <h2>Message form</h2>
        <p className="muted">The contact form is intentionally disabled in the local build because no backend, mailbox or privacy notice has been approved yet.</p>
        <div className="form-grid">
          <label className="field"><span>Name</span><input type="text" disabled placeholder="Not active locally" /></label>
          <label className="field"><span>Email</span><input type="email" disabled placeholder="Not active locally" /></label>
          <label className="field field-wide"><span>Message</span><textarea disabled rows={5} placeholder="Not active locally" /></label>
        </div>
        <button className="button button-secondary" type="button" disabled>Send message (not active)</button>
      </section>
    </main>
  );
}
