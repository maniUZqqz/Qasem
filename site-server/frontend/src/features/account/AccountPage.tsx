/**
 * «حساب من» (`/account`): نام و ایمیل، رمز، خروج از دستگاه‌های دیگر و درخواستِ بستنِ حساب.
 * نمادهای اصلی: default AccountPage().
 * وابسته به: api/client.ts، components/ui.tsx، features/auth/AuthContext.tsx.
 * استفاده می‌شود در: App.tsx.
 */

import { FormEvent, useEffect, useState } from "react";

import { api, errorMessage } from "../../api/client";
import { Alert, Button, Card, ErrorBox, Field, Input, PageHeader, SectionTitle, TextArea } from "../../components/ui";
import { useAuth } from "../auth/AuthContext";

type Note = { ok?: string; error?: string };

/** توکنِ تازهٔ همین دستگاه (پس از باطل شدنِ بقیه) را نگه می‌دارد. */
function keep(tokens: { access: string; refresh: string }) {
  localStorage.setItem("access", tokens.access);
  localStorage.setItem("refresh", tokens.refresh);
}

function Result({ note }: { note: Note }) {
  if (note.error) return <ErrorBox message={note.error} />;
  return note.ok ? <Alert tone="ok">{note.ok}</Alert> : null;
}

export default function AccountPage() {
  const { user } = useAuth();
  const [saved, setSaved] = useState({ first_name: "", email: "" });
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [emailPassword, setEmailPassword] = useState("");
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const [closing, setClosing] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [closePassword, setClosePassword] = useState("");
  const [profileNote, setProfileNote] = useState<Note>({});
  const [passwordNote, setPasswordNote] = useState<Note>({});
  const [closeNote, setCloseNote] = useState<Note>({});

  useEffect(() => {
    api.get("/auth/me/").then(({ data }) => {
      setSaved(data);
      setName(data.first_name ?? "");
      setEmail(data.email ?? "");
    }).catch((err) => setProfileNote({ error: errorMessage(err) }));
    api.get("/auth/close-request/").then(({ data }) => setClosing(data.requested_at)).catch(() => undefined);
  }, []);

  const emailChanged = email.trim().toLowerCase() !== (saved.email ?? "").toLowerCase();

  async function saveProfile(e: FormEvent) {
    e.preventDefault();
    setProfileNote({});
    try {
      const { data } = await api.patch("/auth/me/", { first_name: name, email, password: emailPassword });
      setSaved(data);
      setEmailPassword("");
      setProfileNote({ ok: "ذخیره شد." });
    } catch (err) {
      setProfileNote({ error: errorMessage(err) });
    }
  }

  async function changePassword(e: FormEvent) {
    e.preventDefault();
    if (newPassword !== repeat) {
      setPasswordNote({ error: "دو رمزِ تازه یکی نیستند." });
      return;
    }
    setPasswordNote({});
    try {
      const { data } = await api.post("/auth/password/", { old_password: oldPassword, new_password: newPassword });
      keep(data);
      setOldPassword("");
      setNewPassword("");
      setRepeat("");
      setPasswordNote({ ok: "رمز عوض شد و دستگاه‌های دیگر خارج شدند." });
    } catch (err) {
      setPasswordNote({ error: errorMessage(err) });
    }
  }

  async function logoutOthers() {
    setPasswordNote({});
    try {
      const { data } = await api.post("/auth/logout-others/");
      keep(data);
      setPasswordNote({ ok: "همهٔ دستگاه‌های دیگر خارج شدند." });
    } catch (err) {
      setPasswordNote({ error: errorMessage(err) });
    }
  }

  async function requestClose(e: FormEvent) {
    e.preventDefault();
    setCloseNote({});
    try {
      const { data } = await api.post("/auth/close-request/", { password: closePassword, reason });
      setClosing(data.requested_at);
      setClosePassword("");
    } catch (err) {
      setCloseNote({ error: errorMessage(err) });
    }
  }

  async function cancelClose() {
    try {
      await api.delete("/auth/close-request/");
      setClosing(null);
      setCloseNote({ ok: "درخواست پس گرفته شد." });
    } catch (err) {
      setCloseNote({ error: errorMessage(err) });
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title="حساب من" subtitle={`نام کاربری: ${user?.username ?? ""}`} />

      <Card className="mb-5">
        <SectionTitle>مشخصات</SectionTitle>
        <form onSubmit={saveProfile} className="space-y-3">
          <Field label="نام شما">
            <Input value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" />
          </Field>
          <Field label="ایمیل" hint="برای بازیابی رمز لازم است.">
            <Input type="email" dir="ltr" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </Field>
          {emailChanged && (
            <Field label="رمز فعلی (برای عوض کردن ایمیل)">
              <Input type="password" value={emailPassword} onChange={(e) => setEmailPassword(e.target.value)} required autoComplete="current-password" />
            </Field>
          )}
          <Result note={profileNote} />
          <Button type="submit">ذخیره</Button>
        </form>
      </Card>

      <Card className="mb-5">
        <SectionTitle>رمز عبور</SectionTitle>
        <form onSubmit={changePassword} className="space-y-3">
          <Field label="رمز فعلی">
            <Input type="password" value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} required autoComplete="current-password" />
          </Field>
          <Field label="رمز تازه">
            <Input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required autoComplete="new-password" />
          </Field>
          <Field label="تکرار رمز تازه">
            <Input type="password" value={repeat} onChange={(e) => setRepeat(e.target.value)} required autoComplete="new-password" />
          </Field>
          <Result note={passwordNote} />
          <div className="flex flex-wrap gap-2">
            <Button type="submit">عوض کردن رمز</Button>
            <Button type="button" variant="secondary" onClick={() => void logoutOthers()}>
              خروج از دستگاه‌های دیگر
            </Button>
          </div>
        </form>
      </Card>

      <Card>
        <SectionTitle>بستن حساب</SectionTitle>
        <p className="mb-3 text-sm leading-7" style={{ color: "var(--text-2)" }}>
          با فرستادن درخواست، چیزی خودکار پاک نمی‌شود. تیم پشتیبانی آن را می‌بیند، با شما هماهنگ می‌کند و بعد حساب و
          داده‌های فروشگاه را پاک می‌کند. تا پیش از آن می‌توانید درخواست را پس بگیرید.
        </p>
        <Result note={closeNote} />
        {closing ? (
          <>
            <Alert tone="warn" title="درخواست بستن حساب ثبت شده است">
              تاریخ ثبت: {new Date(closing).toLocaleDateString("fa-IR")}
            </Alert>
            <Button variant="secondary" className="mt-3" onClick={() => void cancelClose()}>
              پس گرفتن درخواست
            </Button>
          </>
        ) : (
          <form onSubmit={requestClose} className="space-y-3">
            <Field label="دلیل (اختیاری)">
              <TextArea rows={2} value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} />
            </Field>
            <Field label="رمز فعلی">
              <Input type="password" value={closePassword} onChange={(e) => setClosePassword(e.target.value)} required autoComplete="current-password" />
            </Field>
            <Button type="submit" variant="secondary">درخواست بستن حساب</Button>
          </form>
        )}
      </Card>
    </div>
  );
}
