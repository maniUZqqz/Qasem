/**
 * «پرداخت‌ها و فاکتورها» در صفحهٔ پلن: وضعیتِ هر پرداخت، فرستادنِ رسیدِ کارت‌به‌کارت و پیوندِ فاکتور.
 * نمادهای اصلی: default PaymentsCard().
 * وابسته به: api/client.ts، components/ui.tsx.
 * استفاده می‌شود در: features/billing/PlanPage.tsx.
 */

import { FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { api, errorMessage } from "../../api/client";
import FilePick from "../../components/FilePick";
import { Badge, Button, Card, EmptyState, ErrorBox, Field, Input, SectionTitle, fa, toman } from "../../components/ui";

export type PaymentRow = {
  id: number;
  invoice_number: string;
  amount_toman: number;
  plan: string;
  provider: string;
  review_state: string;
  review_label: string;
  reject_reason: string;
  has_receipt: boolean;
  tracking_number: string;
  instructions: string;
  created_at: string;
};

const TONE: Record<string, "ok" | "warn" | "bad" | "info" | "neutral"> = {
  approved: "ok",
  in_review: "info",
  awaiting_receipt: "warn",
  rejected: "bad",
  failed: "bad",
};

/** فرمِ رسیدِ یک واریز؛ «ناموفق/رد شده» هم دوباره فرستاده می‌شود. */
function ReceiptForm({ storeId, row, onDone }: { storeId: string; row: PaymentRow; onDone: () => void }) {
  const [tracking, setTracking] = useState(row.tracking_number || "");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function send(e: FormEvent) {
    e.preventDefault();
    if (!file) {
      setError("فایلِ رسید را انتخاب کنید (عکس یا PDF).");
      return;
    }
    const body = new FormData();
    body.append("receipt", file);
    body.append("tracking_number", tracking);
    setBusy(true);
    setError("");
    try {
      await api.post(`/stores/${storeId}/payments/${row.id}/receipt/`, body);
      setFile(null);
      onDone();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={send} className="mt-3 grid gap-3 sm:grid-cols-2">
      <Field label="شمارهٔ پیگیری واریز">
        <Input value={tracking} onChange={(e) => setTracking(e.target.value)} required dir="ltr" inputMode="numeric" />
      </Field>
      <Field label="عکس یا PDF رسید" hint="حداکثر ۸ مگابایت">
        <FilePick accept="image/jpeg,image/png,image/webp,application/pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      </Field>
      <div className="sm:col-span-2">
        <ErrorBox message={error} />
        <Button type="submit" disabled={busy} className="mt-2">
          {busy ? "در حال فرستادن…" : row.has_receipt ? "فرستادن رسیدِ تازه" : "فرستادن رسید"}
        </Button>
      </div>
    </form>
  );
}

export default function PaymentsCard({
  storeId,
  canManage,
  refresh,
  onChanged,
}: {
  storeId: string;
  canManage: boolean;
  /** با هر تغییرِ این عدد فهرست دوباره خوانده می‌شود. */
  refresh: number;
  onChanged: () => void;
}) {
  const [rows, setRows] = useState<PaymentRow[] | null>(null);
  const [error, setError] = useState("");

  async function load() {
    try {
      const { data } = await api.get<{ payments: PaymentRow[] }>(`/stores/${storeId}/billing/`);
      setRows(data.payments ?? []);
      setError("");
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [storeId, refresh]);

  /** فایلِ رسید خصوصی است؛ با همین ورود گرفته و در زبانهٔ تازه باز می‌شود. */
  async function openReceipt(row: PaymentRow) {
    try {
      const { data } = await api.get<Blob>(`/stores/${storeId}/payments/${row.id}/receipt/`, { responseType: "blob" });
      const url = URL.createObjectURL(data);
      const a = document.createElement("a");
      a.href = url;
      a.target = "_blank";
      a.rel = "noopener";
      if (data.type === "application/pdf") a.download = `receipt-${row.invoice_number}.pdf`;
      a.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <div id="payments" className="mb-8">
      <SectionTitle>پرداخت‌ها و فاکتورها</SectionTitle>
      <ErrorBox message={error} />
      <Card padded={false}>
        {!rows || rows.length === 0 ? (
          <EmptyState icon="receipt" title="هنوز پرداختی ثبت نشده" />
        ) : (
          <ul>
            {rows.map((row) => {
              const manual = row.provider === "manual";
              const open = manual && ["awaiting_receipt", "in_review", "rejected"].includes(row.review_state);
              return (
                <li key={row.id} className="p-4" style={{ borderBottom: "1px solid var(--line)" }}>
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <span className="font-bold" style={{ color: "var(--text)" }}>
                      {row.plan} · {toman(row.amount_toman)} تومان
                    </span>
                    <Badge tone={TONE[row.review_state] ?? "neutral"}>{row.review_label}</Badge>
                    <span className="text-xs" style={{ color: "var(--text-3)" }}>
                      {new Date(row.created_at).toLocaleDateString("fa-IR")} · <bdi dir="ltr">{row.invoice_number}</bdi>
                    </span>
                    <span className="mr-auto flex gap-2">
                      {row.has_receipt && (
                        <Button variant="ghost" size="sm" onClick={() => void openReceipt(row)}>
                          دیدن رسید
                        </Button>
                      )}
                      <Link className="u-btn u-btn-ghost u-btn-sm" to={`/stores/${storeId}/invoices/${row.invoice_number}`}>
                        {row.review_state === "approved" ? "فاکتور" : "پیش‌فاکتور"}
                      </Link>
                    </span>
                  </div>
                  {row.review_state === "rejected" && (
                    <p className="mt-2 text-sm" style={{ color: "var(--bad)" }}>دلیلِ رد: {row.reject_reason}</p>
                  )}
                  {row.review_state === "in_review" && (
                    <p className="mt-2 text-sm" style={{ color: "var(--text-2)" }}>
                      رسید با شمارهٔ پیگیری {fa(row.tracking_number)} رسید. پس از بررسی، نتیجه در اعلان‌ها خبر داده می‌شود.
                    </p>
                  )}
                  {open && canManage && row.review_state !== "in_review" && (
                    <>
                      {row.instructions && (
                        <p className="mt-2 whitespace-pre-line text-sm" style={{ color: "var(--text-2)" }}>
                          مبلغ را به این حساب واریز کنید و رسیدش را بفرستید:{"\n"}
                          <bdi>{row.instructions}</bdi>
                        </p>
                      )}
                      <ReceiptForm storeId={storeId} row={row} onDone={() => { void load(); onChanged(); }} />
                    </>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Card>
    </div>
  );
}
