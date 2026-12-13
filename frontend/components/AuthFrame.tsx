import Icon from "./Icons";
import ThemeToggle from "./ThemeToggle";

/** The centred card used by sign-in, sign-up and password pages. */
export default function AuthFrame({ title, subtitle, children, footer }: { title: string; subtitle?: string; children: React.ReactNode; footer?: React.ReactNode }) {
  return (
    <main className="authwrap">
      <div className="authtool"><ThemeToggle /></div>
      <div className="authcard">
        <div className="brand" style={{ padding: 0, marginBottom: 20 }}><i><Icon name="live" size={19} /></i><span>SafeSight<small>Care monitoring</small></span></div>
        <h1>{title}</h1>
        {subtitle && <p className="muted" style={{ marginTop: 6 }}>{subtitle}</p>}
        <div style={{ marginTop: 22 }}>{children}</div>
        {footer && <p className="sm muted" style={{ marginTop: 20, textAlign: "center" }}>{footer}</p>}
      </div>
      <p className="sm muted" style={{ marginTop: 18, display: "flex", gap: 8, alignItems: "center" }}><Icon name="lock" size={14} />Privacy-first monitoring. Alerts are prompts to check on someone, not medical diagnoses.</p>
    </main>
  );
}
