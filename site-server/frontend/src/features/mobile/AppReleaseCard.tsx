/**
 * کارتِ «برنامهٔ گوشی» در «دستگاه‌های موبایل»: نشانیِ دانلود و QR، نسخهٔ روی سایت، گذاشتنِ نسخهٔ تازه و تاریخچه.
 * نمادهای اصلی: default AppReleaseCard().
 * وابسته به: api/client.ts، components/ui.tsx. بک‌اند: apps/mobile/app_views.py (admin/app/).
 * استفاده می‌شود در: features/mobile/MobilePage.tsx.
 */
import { useCallback, useEffect, useState } from "react";

import { api, errorMessage } from "../../api/client";
import FilePick from "../../components/FilePick";
import { Alert, Badge, Button, Card, ErrorBox, Field, SectionTitle, Spinner, Table, TextArea, fa } from "../../components/ui";

/** یک نسخه، همان‌طور که بک‌اند می‌دهد. */
type Release = {
  id: number;
  version: string;
  build: number;
  min_build: number;
  size: number;
  notes: string;
  is_active: boolean;
  has_file: boolean;
  downloads: number;
  published_at: string;
  by: string;
};

const LIST = "/mobile/admin/app/";
const QR = "/api/v1/mobile/app/qr.svg";

/** تابع «mb»: اندازهٔ فایل به مگابایت با رقمِ فارسی. */
const mb = (n: number) => `${fa(Math.max(1, Math.round(n / 1048576)))} مگابایت`;

/** تابع «day»: تاریخِ کوتاهِ شمسی. */
const day = (iso: string) => new Date(iso).toLocaleDateString("fa-IR", { dateStyle: "medium" });

/**
 * کامپوننت React «AppReleaseCard»: گوشی‌ها برنامه را از سایت می‌گیرند و نسخه‌های بعدی را خودشان نصب می‌کنند.
 * بدونِ props. اثر جانبی: GET/POST admin/app/، PATCH admin/app/<id>/. خروجی: JSX.
 */
export default function AppReleaseCard() {
  const [rows, setRows] = useState<Release[] | null>(null);
  const [page, setPage] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [notes, setNotes] = useState("");
  const [required, setRequired] = useState(false);
  const [sent, setSent] = useState<number | null>(null); // percent of the upload; null = not uploading

  /** فهرستِ نسخه‌ها را دوباره می‌خواند. */
  const load = useCallback(async () => {
    try {
      const r = await api.get<{ page_url: string; results: Release[] }>(LIST);
      setRows(r.data.results);
      setPage(r.data.page_url);
    } catch (e) {
      setError(errorMessage(e));
      setRows((old) => old ?? []);
    }
  }, []);
  useEffect(() => void load(), [load]);

  /** فایلِ برگزیده را می‌فرستد؛ سرور خودش نسخه و کلیدِ امضا را از فایل می‌خواند. */
  const publish = async () => {
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    body.append("notes", notes);
    if (required) body.append("required", "1");
    setSent(0);
    setError(null);
    setDone(null);
    try {
      const r = await api.post<Release>(LIST, body, {
        timeout: 0,
        onUploadProgress: (e) => setSent(e.total ? Math.round((100 * e.loaded) / e.total) : 0),
      });
      setDone(`نسخهٔ ${fa(r.data.version)} منتشر شد؛ گوشی‌ها دفعهٔ بعد که برنامه باز شود خبر می‌گیرند.`);
      setFile(null);
      setNotes("");
      setRequired(false);
      await load();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setSent(null);
    }
  };

  /** یک نسخه را برای گوشی‌ها خاموش یا روشن می‌کند. */
  const toggle = async (r: Release) => {
    setError(null);
    try {
      await api.patch(`${LIST}${r.id}/`, { is_active: !r.is_active });
      await load();
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  const live = rows?.find((r) => r.is_active && r.has_file);
  return (
    <Card>
      <SectionTitle>برنامهٔ گوشی</SectionTitle>
      <ErrorBox message={error} />
      {done && <Alert tone="ok">{done}</Alert>}
      {rows === null ? (
        <Spinner />
      ) : (
        <div className="grid gap-4 text-sm leading-7">
          {live ? (
            <div className="flex flex-wrap items-center gap-5">
              <img src={QR} alt="QR صفحهٔ دانلودِ برنامه" width={120} height={120} className="rounded-lg bg-white" />
              <div className="min-w-0 flex-1">
                <div>
                  روی سایت: <b>نسخهٔ {fa(live.version)}</b> · {mb(live.size)} · {fa(live.downloads)} دانلود
                </div>
                <div>
                  نشانیِ دانلود:{" "}
                  <a href={page} target="_blank" rel="noreferrer" dir="ltr" className="break-all underline">
                    {page}
                  </a>
                </div>
                <div style={{ color: "var(--text-3)" }}>
                  دوربینِ گوشی را روی مربع بگیرید تا صفحهٔ دانلود باز شود. نسخه‌های بعدی از داخلِ خودِ برنامه نصب می‌شوند.
                </div>
              </div>
            </div>
          ) : (
            <Alert tone="info" title="هنوز نسخه‌ای روی سایت نیست">
              فایلِ برنامه (APK) را این‌جا بگذارید تا صفحهٔ دانلود باز شود.
            </Alert>
          )}

          <details>
            <summary className="cursor-pointer font-medium">گذاشتنِ نسخهٔ تازه</summary>
            <div className="mt-3 grid gap-3">
              <Field label="فایلِ برنامه (APK)" hint="نسخه و کلیدِ امضا از خودِ فایل خوانده می‌شود؛ فایلِ نادرست پذیرفته نمی‌شود.">
                <FilePick
                  accept=".apk,application/vnd.android.package-archive"
                  onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                />
              </Field>
              <Field label="چه چیزی تازه است؟" hint="همین متن در برنامه و صفحهٔ دانلود نشان داده می‌شود.">
                <TextArea rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} />
              </Field>
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={required} onChange={(e) => setRequired(e.target.checked)} />
                به‌روزرسانی اجباری باشد (نسخه‌های قبلی تا نصبِ این نسخه کار نکنند)
              </label>
              <div>
                <Button disabled={!file || sent !== null} onClick={() => void publish()}>
                  {sent === null ? "انتشار" : `در حالِ فرستادن… ${fa(sent)}٪`}
                </Button>
              </div>
            </div>
          </details>

          {rows.length > 0 && (
            <details>
              <summary className="cursor-pointer font-medium">همهٔ نسخه‌ها ({fa(rows.length)})</summary>
              <Table>
                <thead>
                  <tr>
                    <th>نسخه</th>
                    <th>تاریخ</th>
                    <th>دانلود</th>
                    <th>وضعیت</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.id}>
                      <td>
                        {fa(r.version)} {r.min_build === r.build && <Badge tone="warn">اجباری</Badge>}
                      </td>
                      <td>{day(r.published_at)}</td>
                      <td>{fa(r.downloads)}</td>
                      <td>{!r.has_file ? <Badge>بایگانی</Badge> : r.is_active ? <Badge tone="ok">روشن</Badge> : <Badge tone="bad">خاموش</Badge>}</td>
                      <td>
                        {r.has_file && (
                          <Button size="sm" variant="secondary" onClick={() => void toggle(r)}>
                            {r.is_active ? "خاموش" : "روشن"}
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            </details>
          )}
        </div>
      )}
    </Card>
  );
}
