/**
 * برگهٔ فاکتورِ قابلِ چاپ (`/stores/:id/invoices/:number`)؛ «چاپ» مرورگر همان را PDF هم می‌کند.
 * نمادهای اصلی: default InvoicePage().
 * وابسته به: api/client.ts، components/ui.tsx.
 * استفاده می‌شود در: App.tsx.
 */

import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { api, errorMessage } from "../../api/client";
import { Button, Card, ErrorBox, Spinner, fa, toman } from "../../components/ui";

type Invoice = {
  invoice_number: string;
  paid: boolean;
  status_label: string;
  created_at: string;
  paid_at: string | null;
  reference: string;
  plan: string;
  amount_toman: number;
  period_days: number;
  buyer: { store: string; name: string; email: string };
  seller: { name: string; info: string; address: string; phone: string; email: string };
};

/** فقط خودِ برگه چاپ می‌شود، نه منو و دکمه‌ها. */
const PRINT_CSS = `@media print {
  body * { visibility: hidden; }
  .nm-invoice, .nm-invoice * { visibility: visible; color: #000 !important; }
  .nm-invoice { position: absolute; inset: 0 0 auto 0; background: #fff !important; border: 0 !important; box-shadow: none !important; }
}`;

const day = (value: string) => new Date(value).toLocaleDateString("fa-IR");

export default function InvoicePage() {
  const { id, number } = useParams();
  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get<Invoice>(`/stores/${id}/invoices/${number}/`)
      .then(({ data }) => setInvoice(data))
      .catch((err) => setError(errorMessage(err)));
  }, [id, number]);

  if (error) return <ErrorBox message={error} />;
  if (!invoice) return <Spinner />;

  const rows: [string, string][] = [
    ["شمارهٔ فاکتور", invoice.invoice_number],
    ["تاریخ", day(invoice.paid_at ?? invoice.created_at)],
    ["وضعیت", invoice.paid ? "پرداخت‌شده" : invoice.status_label],
    ...(invoice.reference ? ([["شمارهٔ پیگیری / مرجع", invoice.reference]] as [string, string][]) : []),
  ];
  const seller = [invoice.seller.info, invoice.seller.address, invoice.seller.phone, invoice.seller.email].filter(Boolean);

  return (
    <div className="mx-auto max-w-2xl">
      <style>{PRINT_CSS}</style>
      <div className="mb-4 flex flex-wrap gap-2">
        <Button onClick={() => window.print()}>چاپ یا ذخیرهٔ PDF</Button>
        <Link className="u-btn u-btn-ghost" to={`/stores/${id}/plan`}>بازگشت به پلن و مصرف</Link>
      </div>
      <Card className="nm-invoice">
        <h1 className="mb-4 text-xl font-extrabold" style={{ color: "var(--text)" }}>
          {invoice.paid ? "فاکتور فروش" : "پیش‌فاکتور"}
        </h1>
        <dl className="mb-5 grid gap-1 text-sm">
          {rows.map(([label, value]) => (
            <div key={label} className="flex flex-wrap justify-between gap-2">
              <dt style={{ color: "var(--text-3)" }}>{label}</dt>
              <dd><bdi>{value}</bdi></dd>
            </div>
          ))}
        </dl>
        <div className="mb-5 grid gap-4 text-sm sm:grid-cols-2">
          <div>
            <h2 className="mb-1 font-bold">فروشنده</h2>
            <p>{invoice.seller.name}</p>
            {seller.map((line) => (
              <p key={line} className="whitespace-pre-line"><bdi>{line}</bdi></p>
            ))}
          </div>
          <div>
            <h2 className="mb-1 font-bold">خریدار</h2>
            <p>{invoice.buyer.store}</p>
            <p>{invoice.buyer.name}</p>
            <p><bdi>{invoice.buyer.email}</bdi></p>
          </div>
        </div>
        <div className="flex flex-wrap justify-between gap-2 py-3 text-sm" style={{ borderTop: "1px solid var(--line)" }}>
          <span>اشتراک پلن «{invoice.plan}» ({fa(invoice.period_days)} روز)</span>
          <span>{toman(invoice.amount_toman)} تومان</span>
        </div>
        <div className="flex justify-between gap-2 py-3 font-extrabold" style={{ borderTop: "1px solid var(--line)" }}>
          <span>مبلغ کل</span>
          <span>{toman(invoice.amount_toman)} تومان</span>
        </div>
      </Card>
    </div>
  );
}
