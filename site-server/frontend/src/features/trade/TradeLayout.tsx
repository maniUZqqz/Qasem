/**
 * قابِ بخشِ «تجارت، واردات و صادرات»: سرصفحه، نوارِ زبانه‌های ۱۳ صفحه، نقشِ کاربر (مالک/مدیر می‌نویسند، بیننده
 * فقط می‌بیند، بقیه دسترسی ندارند)، پنجرهٔ راهنمای بافتاری و پنجرهٔ تنظیماتِ اسناد و هشدارها.
 * نمادهای اصلی: default TradeLayout()، SettingsModal().
 * وابسته به: api/client.ts، components/Icon.tsx، components/ui.tsx، features/panel/FlagsContext.tsx،
 * features/trade/{api,context,forms,ui}.
 * استفاده می‌شود در: features/trade/routes.tsx.
 */

import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, NavLink, Outlet, useParams } from "react-router-dom";

import Icon from "../../components/Icon";
import { Alert, Button, Spinner } from "../../components/ui";
import { useFlags } from "../panel/FlagsContext";
import { get, patch, problemOf, tradePath, type Problem, type Rec } from "./api";
import { TradeContext, currencyOptions, incotermOptions, useRefs, type Option, type TradeCtx } from "./context";
import { RecordModal, type FieldSpec } from "./forms";
import { HelpDrawer, Muted } from "./ui";
import "./trade.css";

/** زبانه‌های قاب: کلیدِ رجیستری، مسیرِ نسبی، برچسب. */
const TABS: { key: string; to: string; label: string; end?: boolean }[] = [
  { key: "trade_home", to: "", label: "نمای کلی", end: true },
  { key: "trade_deals", to: "deals", label: "پرونده‌ها" },
  { key: "trade_parties", to: "parties", label: "طرف‌ها" },
  { key: "trade_fairs", to: "fairs", label: "نمایشگاه‌ها" },
  { key: "trade_rfqs", to: "rfqs", label: "استعلام‌ها" },
  { key: "trade_market", to: "market", label: "بازار" },
  { key: "trade_products", to: "products", label: "کالا و HS" },
  { key: "trade_calc", to: "calculators", label: "ماشین‌حساب‌ها" },
  { key: "trade_shipments", to: "shipments", label: "محموله‌ها" },
  { key: "trade_payments", to: "payments", label: "پرداخت و L/C" },
  { key: "trade_currency", to: "currency", label: "ارز و تعهد" },
  { key: "trade_reports", to: "reports", label: "گزارش‌ها" },
  { key: "trade_learn", to: "learn", label: "آموزش" },
];

/** نقش‌هایی که بخشِ تجارت را می‌بینند (با `apps/stores/access.py` یکی است). */
const CAN_READ = new Set(["OWNER", "ADMIN", "VIEWER"]);
/** نقش‌هایی که در بخشِ تجارت می‌نویسند. */
const CAN_WRITE = new Set(["OWNER", "ADMIN"]);

/** فیلدهای تنظیماتِ اسناد و هشدارها (`PATCH /stores/<id>/trade/settings/`). */
function settingFields(currencies: Option[], incoterms: Option[]): FieldSpec[] {
  return [
    { key: "legal_name_fa", label: "نامِ شرکت (فارسی)", help: "field_commercial_card" },
    { key: "legal_name_en", label: "Company name (English)", ltr: true, hint: "روی اسنادِ انگلیسی چاپ می‌شود." },
    { key: "address_fa", label: "نشانی (فارسی)", type: "textarea", span: 2 },
    { key: "address_en", label: "Address (English)", type: "textarea", ltr: true, span: 2 },
    { key: "phone", label: "تلفن", type: "tel" },
    { key: "email", label: "ایمیل", type: "email" },
    { key: "website", label: "وب‌سایت", type: "url" },
    { key: "economic_code", label: "کدِ اقتصادی", ltr: true },
    { key: "national_id", label: "شناسهٔ ملی", ltr: true },
    { key: "commercial_card_no", label: "شمارهٔ کارتِ بازرگانی", ltr: true },
    { key: "commercial_card_expiry", label: "انقضای کارتِ بازرگانی", type: "date", hint: "پیش از انقضا هشدار می‌گیرید." },
    { key: "bank_details_en", label: "مشخصاتِ بانکیِ روی اسناد (انگلیسی)", type: "textarea", ltr: true, span: 2, hint: "نامِ بانک، IBAN/SWIFT؛ در پیش‌فاکتور و فاکتور می‌آید." },
    { key: "default_currency", label: "ارزِ پیش‌فرض", type: "select", options: currencies },
    { key: "default_incoterm", label: "اینکوترمزِ پیش‌فرض", type: "select", options: incoterms, help: "field_incoterm" },
    { key: "vat_pct", label: "نرخِ ارزش‌افزودهٔ پیش‌فرض (٪)", type: "number", hint: "خالی = از پارامترِ مقرراتی خوانده می‌شود." },
    { key: "alert_days_ahead", label: "هشدار از چند روز مانده", type: "number", decimals: false },
    { key: "doc_footer_fa", label: "پانوشتِ اسنادِ فارسی", type: "textarea", span: 2 },
    { key: "doc_footer_en", label: "Document footer (English)", type: "textarea", ltr: true, span: 2 },
    { key: "rates_url", label: "نشانیِ دریافتِ خودکارِ نرخِ ارز (اختیاری)", type: "url", ltr: true, span: 2, hint: "فقط نشانیِ خودتان؛ برنامه هیچ نشانیِ بیرونیِ پیش‌فرضی صدا نمی‌زند." },
    { key: "rates_enabled", label: "دریافتِ خودکارِ نرخ", type: "check", placeholder: "روشن" },
  ];
}


/** پنجرهٔ تنظیماتِ اسناد و هشدارها؛ مقدارِ فعلی را می‌خواند و با PATCH ذخیره می‌کند. */
export function SettingsModal({ storeId, onClose }: { storeId: string; onClose: () => void }) {
  const refs = useRefs();
  const [row, setRow] = useState<Rec | null>(null);
  useEffect(() => {
    get<Rec>(`${tradePath(storeId)}/settings/`).then(setRow).catch(() => setRow({}));
  }, [storeId]);
  if (!row || !refs) {
    return (
      <div className="tr-modal-back">
        <Spinner size={28} />
      </div>
    );
  }
  return (
    <RecordModal
      title="تنظیماتِ اسناد و هشدارها"
      wide
      fields={settingFields(currencyOptions(refs), incotermOptions(refs))}
      row={row}
      save={(body) => patch<Rec>(`${tradePath(storeId)}/settings/`, body)}
      onClose={onClose}
      onSaved={onClose}
      extra={<Muted>این مشخصات روی پیش‌فاکتور، فاکتور و پکینگ‌لیست چاپ می‌شود و هشدارها از روی آن‌ها ساخته می‌شود.</Muted>}
    />
  );
}

/**
 * قاب: نقشِ کاربر را از `GET /stores/<id>/` می‌خواند؛ بدونِ دسترسی فقط پیامِ توضیح نشان می‌دهد؛ وگرنه
 * زبانه‌ها و `Outlet` را رندر می‌کند و زمینهٔ `useTrade` را فراهم می‌کند.
 */
export default function TradeLayout() {
  const { id: storeId = "" } = useParams<{ id: string }>();
  const { pageEnabled } = useFlags();
  const [role, setRole] = useState<string | null | undefined>(undefined);
  const [storeName, setStoreName] = useState("");
  const [helpKey, setHelpKey] = useState<string | null>(null);
  const [settings, setSettings] = useState(false);
  const [version, setVersion] = useState(0);
  // خطای بارگذاریِ فروشگاه که «نبودِ دسترسی» نیست (۴۲۹ تعدادِ درخواست، ۵xx، قطعِ شبکه) + شمارندهٔ «دوباره امتحان کنید»
  const [loadErr, setLoadErr] = useState<Problem | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    setLoadErr(null);
    get<Rec>(`/stores/${storeId}/`)
      .then((s) => {
        if (!alive) return;
        setRole(s.my_role ?? null);
        setStoreName(s.name ?? "");
      })
      .catch((e) => {
        if (!alive) return;
        const pr = problemOf(e);
        // ۴۰۳/۴۰۴ یعنی واقعاً عضو نیست؛ بقیه خطای موقتِ بارگذاری است
        if (pr.status === 403 || pr.status === 404) setRole(null);
        else setLoadErr(pr);
      });
    return () => {
      alive = false;
    };
  }, [storeId, attempt]);

  const bump = useCallback(() => setVersion((v) => v + 1), []);
  const ctx = useMemo<TradeCtx>(
    () => ({
      storeId,
      role: role ?? null,
      canWrite: !!role && CAN_WRITE.has(role),
      openHelp: setHelpKey,
      openSettings: () => setSettings(true),
      version,
      bump,
    }),
    [storeId, role, version, bump],
  );

  if (loadErr) {
    return (
      <div className="u-rise space-y-3" data-testid="trade-load-error">
        <h1 className="text-2xl font-extrabold" style={{ color: "var(--text)" }}>تجارت، واردات و صادرات</h1>
        <Alert tone="warn" title="بخش بارگذاری نشد">
          {loadErr.status === 429 ? "تعدادِ درخواست‌ها در یک دقیقه زیاد بوده است؛ چند ثانیه صبر کنید و دوباره امتحان کنید." : loadErr.message}
        </Alert>
        <Button type="button" variant="secondary" size="sm" onClick={() => { setRole(undefined); setAttempt((n) => n + 1); }}>
          دوباره امتحان کنید
        </Button>
      </div>
    );
  }
  if (role === undefined) {
    return (
      <div className="flex justify-center py-16">
        <Spinner size={28} />
      </div>
    );
  }
  if (!role || !CAN_READ.has(role)) {
    return (
      <div className="u-rise space-y-3">
        <h1 className="text-2xl font-extrabold" style={{ color: "var(--text)" }}>تجارت، واردات و صادرات</h1>
        <Alert tone="warn" title="این بخش برای نقشِ شما باز نیست">
          بخشِ تجارت فقط برای مالک و مدیرِ فروشگاه (با امکانِ نوشتن) و بیننده (فقط دیدن) است. برای دسترسی از مالکِ فروشگاه بخواهید نقشِ شما را در «اعضا و دسترسی» تغییر دهد.
        </Alert>
      </div>
    );
  }

  return (
    <TradeContext.Provider value={ctx}>
      <div className="u-rise space-y-4" data-testid="trade-root">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <Link to={`/stores/${storeId}`} className="u-back">
              <Icon name="back" size={15} />
              بازگشت به فروشگاه
            </Link>
            <h1 className="mt-1 text-2xl font-extrabold" style={{ color: "var(--text)" }}>
              تجارت، واردات و صادرات
            </h1>
            <p className="text-xs" style={{ color: "var(--text-3)" }}>
              {storeName ? `${storeName} — ` : ""}
              پرونده‌های واردات و صادرات، ماشین‌حساب‌ها، اسناد و آموزشِ گام‌به‌گام در یک جا.
              {!ctx.canWrite && " (حالتِ فقط‌دیدن)"}
            </p>
          </div>
          {ctx.canWrite && (
            <Button type="button" variant="secondary" size="sm" onClick={() => setSettings(true)}>
              <Icon name="settings" size={14} /> تنظیماتِ اسناد و هشدارها
            </Button>
          )}
        </div>

        <nav className="u-tabs tr-nav" aria-label="بخش‌های تجارت">
          {TABS.filter((t) => pageEnabled(t.key)).map((t) => (
            <NavLink key={t.key} to={t.to ? `/stores/${storeId}/trade/${t.to}` : `/stores/${storeId}/trade`} end={t.end} className={({ isActive }) => `u-tab ${isActive ? "active" : ""}`}>
              {t.label}
            </NavLink>
          ))}
        </nav>

        <Outlet />
      </div>
      <HelpDrawer k={helpKey} onClose={() => setHelpKey(null)} />
      {settings && <SettingsModal storeId={storeId} onClose={() => { setSettings(false); bump(); }} />}
    </TradeContext.Provider>
  );
}
