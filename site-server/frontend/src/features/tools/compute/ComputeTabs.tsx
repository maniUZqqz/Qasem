/**
 * نوارِ زبانه‌های «سرورهای پردازش»: سرورها، برنامهٔ زمانی، صفِ پردازش، آزمونِ خودکار، گزارش و دانلودِ مدل‌ها.
 * همهٔ صفحه‌های بخشِ پردازش (و صفحهٔ «برنامهٔ زمانیِ پردازش» که منوی جدا ندارد) از همین نوار به هم می‌رسند.
 * نمادهای اصلی: COMPUTE_TABS، default ComputeTabs()، ComputeFrame().
 * وابسته به: components/Icon.tsx، ./compute-tabs.css.
 * استفاده می‌شود در: App.tsx (هر مسیرِ /tools/compute/* و /tools/models با ComputeFrame پوشانده می‌شود).
 */

import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";

import Icon, { type IconName } from "../../../components/Icon";
import "./compute-tabs.css";

/** زبانه‌های بخشِ پردازش به ترتیبِ نمایش؛ `to` همان مسیرِ صفحه است */
export const COMPUTE_TABS: { to: string; label: string; icon: IconName; end?: boolean }[] = [
  { to: "/tools/compute", label: "سرورها", icon: "cpu", end: true },
  { to: "/tools/compute/schedule", label: "برنامهٔ زمانی", icon: "clock", end: true },
  { to: "/tools/compute/queue", label: "صفِ پردازش", icon: "inbox", end: true },
  { to: "/tools/compute/selftest", label: "آزمونِ خودکار", icon: "check", end: true },
  { to: "/tools/compute/report", label: "گزارش", icon: "chart", end: true },
  { to: "/tools/models", label: "دانلودِ مدل‌ها", icon: "download", end: true },
];

/**
 * نوارِ زبانه‌ها.
 * بدونِ props. خروجی: JSX (nav با لینکِ هر زبانه؛ زبانهٔ فعال aria-current می‌گیرد).
 */
export default function ComputeTabs() {
  return (
    <nav className="nmct" aria-label="بخشِ سرورهای پردازش" data-testid="compute-tabs">
      {COMPUTE_TABS.map((t) => (
        <NavLink key={t.to} to={t.to} end={t.end} className={({ isActive }) => `nmct-tab${isActive ? " on" : ""}`} data-testid={`compute-tab-${t.to.split("/").pop()}`}>
          <Icon name={t.icon} size={14} /> {t.label}
        </NavLink>
      ))}
    </nav>
  );
}

/**
 * قابِ صفحه‌های بخشِ پردازش: نوارِ زبانه‌ها بالا و خودِ صفحه زیرش.
 * ورودی: children (صفحه). خروجی: JSX.
 */
export function ComputeFrame({ children }: { children: ReactNode }) {
  return (
    <>
      <ComputeTabs />
      {children}
    </>
  );
}
