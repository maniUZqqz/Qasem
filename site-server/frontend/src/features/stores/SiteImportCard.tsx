/**
 * کارتِ «ساخت فروشگاه از روی سایت» در داشبوردِ فروشگاه‌ها: نشانیِ سایتِ خودتان را می‌دهید، NM آن را مؤدبانه می‌خواند
 * (یک درخواست در ثانیه) و فروشگاه، برند، دسته‌ها و «مهم‌ترین محصول‌ها» (با جدولِ سایز/کدِ فشرده و یک عکسِ سبک) را می‌سازد؛ همه‌چیز را نمی‌آورد تا فروشگاه سنگین نشود.
 * نمادهای اصلی: default SiteImportCard(), type SiteImportRow.
 * وابسته به: api/client.ts، components/ui.tsx، بک‌اندِ apps/site_import (/site-import/).
 * استفاده می‌شود در: features/stores/DashboardPage.tsx.
 */

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { api, errorMessage } from "../../api/client";
import { Alert, Button, Card, ErrorBox, Field, Input, fa } from "../../components/ui";

/** نوعِ «SiteImportRow»: یک ورودِ فروشگاه از سایت، همان‌طور که API برمی‌گرداند. */
export type SiteImportRow = {
  id: number;
  url: string;
  host: string;
  state: "PENDING" | "CRAWLING" | "BUILDING" | "DONE" | "FAILED";
  state_label: string;
  message: string;
  store_id: number | null;
  stats: Record<string, number>;
  missing: { text: string }[];
  warnings: string[];
};

const ACTIVE = ["PENDING", "CRAWLING", "BUILDING"];

/**
 * کامپوننت React «SiteImportCard»: فرمِ ورودِ فروشگاه از سایت و نمایشِ پیشرفت و نتیجه.
 * ورودی (props): onDone — بعد از پایانِ موفقِ ورود صدا زده می‌شود تا فهرستِ فروشگاه‌ها دوباره بارگذاری شود.
 * هوک‌ها: useState×6، useRef×1، useCallback×1، useEffect×2.
 * اثر جانبی: فراخوانی POST /site-import/، GET /site-import/ و GET /site-import/{id}/ (هر ۴ ثانیه تا پایانِ کار).
 * خروجی: JSX.
 */
export default function SiteImportCard({ onDone }: { onDone: () => void | Promise<void> }) {
  const [url, setUrl] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [row, setRow] = useState<SiteImportRow | null>(null);
  const timer = useRef<number | null>(null);

  /**
   * تابعِ پایدار (useCallback) «watch»: وضعیتِ ورودِ id را می‌پرسد و تا پایانِ کار هر ۴ ثانیه تکرار می‌کند.
   * ورودی: id: number. خروجی: Promise. اثر جانبی: GET /site-import/{id}/؛ تغییر state: setRow، setError؛ پایانِ موفق ⇒ onDone().
   */
  const watch = useCallback(
    async (id: number) => {
      try {
        const { data } = await api.get<SiteImportRow>(`/site-import/${id}/`);
        setRow(data);
        if (ACTIVE.includes(data.state)) {
          timer.current = window.setTimeout(() => void watch(id), 4000);
        } else if (data.state === "DONE") {
          await onDone();
        }
      } catch (err) {
        setError(errorMessage(err));
      }
    },
    [onDone],
  );

  useEffect(() => {
    // اگر ورودی در جریان است (صفحه بسته و دوباره باز شده) همان را دنبال می‌کنیم.
    void (async () => {
      try {
        const { data } = await api.get<SiteImportRow[]>("/site-import/");
        const live = data.find((r) => ACTIVE.includes(r.state));
        if (live) {
          setRow(live);
          void watch(live.id);
        }
      } catch {
        /* فهرست اختیاری است */
      }
    })();
    return () => {
      if (timer.current) window.clearTimeout(timer.current);
    };
  }, [watch]);

  /**
   * تابع «start»: ورودِ تازه را شروع می‌کند.
   * ورودی: e: FormEvent. اثر جانبی: POST /site-import/؛ تغییر state: setBusy، setError، setRow؛ سپس پیگیریِ وضعیت.
   */
  const start = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { data } = await api.post<SiteImportRow>("/site-import/", { url, name: name || undefined });
      setRow(data);
      void watch(data.id);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const running = !!row && ACTIVE.includes(row.state);
  const st = row?.stats ?? {};

  return (
    <Card>
      <h3 className="font-bold text-slate-800">ساخت فروشگاه از روی سایت</h3>
      <p className="mt-1 text-sm text-slate-500">
        نشانیِ سایتِ خودتان را بدهید؛ NM آن را مؤدبانه می‌خواند (یک درخواست در ثانیه) و فروشگاه، برند، دسته‌ها و مهم‌ترین محصول‌ها را می‌سازد
        (برای هر محصول یک عکسِ سبک و جدولِ سایز و کد به‌صورتِ متنِ فشرده؛ نه هزاران ردیفِ سایز). فقط آنچه در سایت هست ثبت می‌شود؛ قیمتِ منتشرنشده «استعلام» می‌ماند
        و چیزی منتشر یا فرستاده نمی‌شود.
      </p>
      <form onSubmit={start} className="mt-4 grid gap-4 sm:grid-cols-2">
        <Field label="نشانیِ سایت *">
          <Input dir="ltr" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://example.com" required disabled={running} />
        </Field>
        <Field label="نامِ فروشگاه (اگر با نامِ سایت فرق دارد)">
          <Input value={name} onChange={(e) => setName(e.target.value)} disabled={running} />
        </Field>
        <div className="sm:col-span-2">
          <Button type="submit" disabled={busy || running || !url.trim()}>
            {running ? "در حال خواندنِ سایت…" : "خواندنِ سایت و ساختِ فروشگاه"}
          </Button>
        </div>
      </form>
      <ErrorBox message={error} />
      {row && (
        <div className="mt-4 space-y-3">
          <Alert tone={row.state === "DONE" ? "ok" : row.state === "FAILED" ? "bad" : "info"} title={`${row.host} — ${row.state_label}`}>
            {row.message}
          </Alert>
          {row.state === "DONE" && (
            <>
              <p className="text-sm text-slate-700">
                {fa(st.categories_total ?? st.categories ?? 0)} دسته · {fa(st.products ?? (st.products_new ?? 0) + (st.products_updated ?? 0) + (st.products_unchanged ?? 0))} محصولِ مهم
                {st.site_products ? ` (از ${fa(st.site_products)} محصولِ سایت)` : ""} · {fa(st.images ?? 0)} عکسِ سبک
                {st.site_variants ? ` · ${fa(st.site_variants)} سایز و کدِ سایت (در متنِ محصول‌ها)` : ""}
                {row.store_id ? (
                  <>
                    {" — "}
                    <Link className="text-violet-600" to={`/stores/${row.store_id}`}>
                      رفتن به فروشگاه
                    </Link>
                  </>
                ) : null}
              </p>
              {row.missing.length > 0 && (
                <Alert tone="warn" title="این‌ها در سایت پیدا نشد (خودتان تکمیل کنید)">
                  <ul className="list-disc pr-5 text-sm">
                    {row.missing.map((m) => (
                      <li key={m.text}>{m.text}</li>
                    ))}
                  </ul>
                </Alert>
              )}
            </>
          )}
        </div>
      )}
    </Card>
  );
}
