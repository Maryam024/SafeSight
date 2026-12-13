"use client";
import Link from "next/link";
import Icon from "@/components/Icons";
import { useLive } from "@/lib/useLive";

export default function Notifications() {
  const { system, patients, caregivers } = useLive();
  const active = patients.filter((p) => p.is_active);
  const unassigned = active.filter((p) => !caregivers.some((c) => c.is_active && c.patients.some((x) => x.id === p.id)));
  return (
    <>
      <section className="card">
        <h2>Who is told about what</h2>
        <dl className="kv">
          <dt>A registered patient</dt><dd>Their assigned caregivers only, by Telegram and email. Nobody else hears about them.</dd>
          <dt>A visitor</dt><dd>Nobody. The visit is logged in the timeline, but even a fall by a visitor sends no alert.</dd>
          <dt>No face in view</dt><dd>{active.length === 1 ? `With one registered patient (${active[0].full_name}), the person is assumed to be them.` : active.length > 1 ? (system?.unidentified_policy === "ignore" ? "Ignored: with several patients and no visible face, SafeSight cannot tell whose alert it is." : "Sent to every caregiver to be safe, because with several patients and no visible face SafeSight cannot tell whose alert it is.") : "With nobody registered, alerts use the shared fallback recipients."}</dd>
          <dt>Shared fallback</dt><dd>{system ? (system.fallback_telegram || system.fallback_emails ? `Used only when a patient has no caregiver assigned (${[system.fallback_telegram && "a Telegram chat", system.fallback_emails && `${system.fallback_emails} email address${system.fallback_emails > 1 ? "es" : ""}`].filter(Boolean).join(" and ")} set in backend/.env).` : "Not set up. Without it, a patient with no caregiver is only alerted on this dashboard.") : "…"}</dd>
        </dl>
        {unassigned.length > 0 && <p className="notice" style={{ marginTop: 14 }}>No caregiver is assigned to {unassigned.map((p) => p.full_name).join(", ")}. <Link href="/patients/caregivers">Assign one</Link>.</p>}
        <p className="sm muted" style={{ marginTop: 12 }}>The “no face in view” rule can be changed with <code>UNIDENTIFIED_POLICY=alert|ignore</code> in <code>backend/.env</code>. Health notes are never put in any message.</p>
      </section>
      <section className="card">
        <h2>How alerts reach people</h2>
        <dl className="kv">
          <dt>This dashboard</dt><dd>Always. A red alert card appears and the bell shows a count.</dd>
          <dt>Telegram</dt><dd>If a bot is set up. The message has an “Acknowledge” button, and reminders repeat up to 3 times if nobody answers.</dd>
          <dt>Email</dt><dd>If addresses are set. The email holds a safe link that asks for confirmation before it marks the alert as seen.</dd>
          <dt>First response wins</dt><dd>When one person presses “I've seen this” anywhere, everyone sees who did and the reminders stop.</dd>
        </dl>
      </section>
      <section className="card">
        <h2>Set up Telegram (about 5 minutes)</h2>
        <ol className="steps">
          <li><div><h3>Create a bot</h3><p className="muted">In Telegram, message <b>@BotFather</b>, send <code>/newbot</code> and copy the token.</p></div></li>
          <li><div><h3>Add the token</h3><p className="muted">Copy <code>backend/.env.example</code> to <code>backend/.env</code> and set <code>TELEGRAM_BOT_TOKEN</code>.</p></div></li>
          <li><div><h3>Start the bot</h3><pre>cd backend{"\n"}python manage.py run_telegram_bot</pre></div></li>
          <li><div><h3>Find your ids</h3><p className="muted">Open your bot, press Start and send <code>/whoami</code>. Put the chat id in <code>TELEGRAM_CHAT_ID</code> and your user id in <code>TELEGRAM_ALLOWED_USER_IDS</code>. Restart the backend and the bot.</p></div></li>
          <li><div><h3>Test it</h3><pre>cd worker{"\n"}python fake_worker.py --fall</pre><p className="muted">You should receive a message with an Acknowledge button.</p></div></li>
        </ol>
      </section>
      <section className="card">
        <h2>Email (Resend) and reminders</h2>
        <p className="muted">Emails are sent through Resend from your own verified domain. In <code>backend/.env</code> set <code>RESEND_API_KEY</code> (from resend.com &gt; API keys) and <code>EMAIL_FROM</code>, for example <code>SafeSight &lt;alerts@maryam-dev.me&gt;</code>. Restart the backend afterwards. Without a key, emails are only printed in the backend terminal.</p>
        <p className="muted" style={{ marginTop: 10 }}>Each caregiver gets their own email (never a shared To: line). A signed-up caregiver is emailed only after confirming their address. Reminder timing uses <code>REMIND_AFTER_S</code>, <code>REMIND_EVERY_S</code> and <code>MAX_REMINDERS</code>.</p>
        <p className="notice" style={{ marginTop: 12, display: "flex", gap: 10 }}><Icon name="shield" size={18} /><span>Access is protected: everyone signs in, and each caregiver sees only their own patients. Administrators manage accounts under Settings &gt; Users.</span></p>
      </section>
    </>
  );
}
