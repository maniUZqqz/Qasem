/**
 * «پشتیبانی» (`/support`): پیام به تیم (همان فرمِ تماسِ سایت)، راه‌های تماسِ تنظیم‌شده و پیوندِ قوانین.
 * نمادهای اصلی: default SupportPage().
 * وابسته به: api/client.ts، components/ui.tsx، features/auth/AuthContext.tsx، features/auth/LegalLinks.tsx.
 * استفاده می‌شود در: App.tsx.
 */

import { FormEvent, useEffect, useState } from "react";

import { api, errorMessage } from "../../api/client";
import { Alert, Button, Card, ErrorBox, Field, Input, PageHeader, TextArea } from "../../components/ui";
import { useAuth } from "../auth/AuthContext";
import LegalLinks from "../auth/LegalLinks";

export default function SupportPage() {
  const { user } = useAuth();
  const [contact, setContact] = useState<{ email?: string; instagram?: string }>({});
  const [name, setName] = useState(user?.username ?? "");
  const [email, setEmail] = useState(user?.email ?? "");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    // فقط آنچه در تنظیماتِ سایت نوشته شده نشان داده می‌شود
    api.get("/site/settings/").then(({ data }) => setContact(data ?? {})).catch(() => undefined);
  }, []);

  async function send(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.post("/leads/", { name, email, message, subject: "SUPPORT", source_path: "/panel/support" });
      setSent(true);
      setMessage("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title="پشتیبانی" subtitle="سؤال، مشکل یا درخواست خرید؛ پیامتان به تیم پشتیبانی می‌رسد." />

      {(contact.email || contact.instagram) && (
        <Card className="mb-5">
          {contact.email && (
            <p className="text-sm">
              ایمیل: <a className="underline" href={`mailto:${contact.email}`}><bdi dir="ltr">{contact.email}</bdi></a>
            </p>
          )}
          {contact.instagram && (
            <p className="mt-1 text-sm">
              <a className="underline" href={contact.instagram} target="_blank" rel="noopener noreferrer">صفحهٔ اینستاگرام ما</a>
            </p>
          )}
        </Card>
      )}

      <Card>
        {sent && (
          <div className="mb-3">
            <Alert tone="ok">پیام شما ثبت شد. جواب را به ایمیلی که نوشته‌اید می‌فرستیم.</Alert>
          </div>
        )}
        <form onSubmit={send} className="space-y-3">
          <Field label="نام">
            <Input value={name} onChange={(e) => setName(e.target.value)} required />
          </Field>
          <Field label="ایمیل">
            <Input type="email" dir="ltr" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </Field>
          <Field label="پیام">
            <TextArea rows={5} value={message} onChange={(e) => setMessage(e.target.value)} required />
          </Field>
          <ErrorBox message={error} />
          <Button type="submit" disabled={busy}>{busy ? "در حال فرستادن…" : "فرستادن پیام"}</Button>
        </form>
      </Card>

      <LegalLinks />
    </div>
  );
}
