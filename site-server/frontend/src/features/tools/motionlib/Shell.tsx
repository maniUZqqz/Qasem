/**
 * قابِ «کتابخانهٔ حرکت و مدل»: عنوان، نوارِ زبانه‌ها، وضعیتِ سرورِ پردازش و Context ِ مشترک (`useMl`).
 * نمادهای اصلی: default Shell()، useMl()، TABS، tabHref() (نشانیِ مطلقِ زبانه‌ها).
 * وابسته به: api/client.ts، components/Icon.tsx، components/ui.tsx، ./api، ./motionlib.css.
 * استفاده می‌شود در: features/tools/motionlib/index.tsx.
 */

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { NavLink, Outlet, useParams } from "react-router-dom";

import { errorMessage } from "../../../api/client";
import Icon, { type IconName } from "../../../components/Icon";
import { Alert, Badge, ErrorBox, PageHeader, Spinner } from "../../../components/ui";
import { mlApi, type Overview } from "./api";
import "./motionlib.css";

type Ctx = {
  storeId: string;
  api: ReturnType<typeof mlApi>;
  overview: Overview;
  reload: () => Promise<void>;
};

const C = createContext<Ctx | null>(null);

/** هوکِ دسترسی به Context ِ کتابخانه (فقط داخلِ Shell). */
export function useMl(): Ctx {
  const c = useContext(C);
  if (!c) throw new Error("useMl: outside Shell");
  return c;
}

/** زبانه‌های کتابخانه؛ `to` بخشِ بعد از `/stores/:id/motion-library` است ("" = خودِ کتابخانه). */
export const TABS: { to: string; end?: boolean; label: string; icon: IconName }[] = [
  { to: "", end: true, label: "حرکت‌ها", icon: "film" },
  { to: "models", label: "مدل‌ها و سازندهٔ شخصیت", icon: "box" },
  { to: "builder", label: "حرکت‌ساز", icon: "sparkle" },
  { to: "export", label: "خروجی (Blender / رُبلاکس)", icon: "download" },
  { to: "upload", label: "بارگذاری", icon: "plus" },
  { to: "sources", label: "منابع و مجوزها", icon: "info" },
];

/** نشانیِ مطلقِ یک زبانه (ورودی: شناسهٔ فروشگاه و `to` ِ زبانه؛ خروجی: مسیرِ کامل).
 * چرا مطلق؟ مسیرِ والد ستاره‌دار است (`motion-library/*`)؛ پیوندِ نسبی به نشانیِ فعلی اضافه می‌شد و با هر کلیک
 * نشانی بلندتر و صفحه خالی می‌شد (…/models/builder/export). */
export function tabHref(storeId: string, to: string): string {
  const base = `/stores/${storeId}/motion-library`;
  return to ? `${base}/${to}` : base;
}

/** قابِ بخش. */
export default function Shell() {
  const { id = "" } = useParams();
  const [overview, setOverview] = useState<Overview | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const api = useMemo(() => mlApi(id), [id]);

  const reload = useCallback(async () => {
    try {
      setOverview(await api.overview());
      setErr(null);
    } catch (e) {
      setErr(errorMessage(e));
    }
  }, [api]);

  useEffect(() => {
    void reload();
  }, [reload]);

  if (err) return <ErrorBox message={err} />;
  if (!overview)
    return (
      <div className="py-16 text-center">
        <Spinner />
      </div>
    );

  return (
    <C.Provider value={{ storeId: id, api, overview, reload }}>
      <div className="ml-root">
        <PageHeader
          title="کتابخانهٔ حرکت و مدل"
          subtitle="حرکت‌های طبیعی با مجوزِ تجاریِ آزاد، مدل‌های آماده، ساختنِ مدل و حرکتِ خودتان، و خروجی برای Blender و رُبلاکس"
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="brand">{overview.library_clips.toLocaleString("fa-IR")} حرکتِ کتابخانه</Badge>
              <Badge tone="neutral">{overview.models.toLocaleString("fa-IR")} مدل</Badge>
              <Badge tone={overview.node.ready ? "ok" : "warn"}>سرورِ پردازش: {overview.node.text}</Badge>
            </div>
          }
        />
        <nav className="ml-tabs" aria-label="زبانه‌های کتابخانهٔ حرکت">
          {TABS.map((t) => (
            <NavLink key={t.to} to={tabHref(id, t.to)} end={t.end} className={({ isActive }) => "ml-tab" + (isActive ? " ml-tab-on" : "")}>
              <Icon name={t.icon} size={16} /> {t.label}
            </NavLink>
          ))}
        </nav>
        {!overview.node.ready && (
          <Alert tone="info" title="سرورِ پردازش">
            کارهای سنگین (وارد کردنِ FBX/blend، اسکلت‌گذاریِ خودکار، خروجیِ Blender و رُبلاکس، پیش‌نمایشِ ویدیویی) روی سرورِ پردازش با Blender انجام می‌شوند. اکنون: {overview.node.text}. هیچ‌چیز از دست
            نمی‌رود؛ کارها در صفِ ماندگار می‌مانند و با روشن‌شدنِ سرور خودکار انجام می‌شوند. دیدنِ حرکت‌ها، بارگذاریِ BVH و GLB/VRM، سازنده و حرکت‌ساز به سرورِ پردازش نیاز ندارند.
          </Alert>
        )}
        <Outlet />
      </div>
    </C.Provider>
  );
}
