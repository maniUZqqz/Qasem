/**
 * کارتِ «از پیام تا مشتری»: چند نفر پیام گرفتند، جواب دادند، علاقه‌مند شدند و مشتری شدند؛ به تفکیکِ کانال.
 * داده: `conversion` در GET /growth/dashboard/ (backend: analytics/conversion.py). نمونهٔ کوچک ⇒ درصد نمی‌آید.
 * استفاده می‌شود در: features/growth/pages/DashboardPage.tsx.
 */

import { Link } from "react-router-dom";

import { Card, SectionTitle, fa } from "../../../../components/ui";
import { num } from "../../format";
import type { ConversionRow, Dashboard } from "../../types";

/** درصدِ یک خانه؛ null یعنی هنوز آن‌قدر پیام نرفته که درصد معنی بدهد. */
const percent = (value: number | null) => (value === null ? "" : ` (${fa(value)}٪)`);

/** یک سطرِ جدول: پیام گرفته، جواب داده، علاقه‌مند، مشتری. */
function Row({ label, row, strong }: { label: string; row: ConversionRow; strong?: boolean }) {
  return (
    <tr style={{ borderTop: "1px solid var(--line)", fontWeight: strong ? 700 : 400 }}>
      <td className="py-2 pe-3">{label}</td>
      <td className="py-2 pe-3 u-num">{num(row.contacted)}</td>
      <td className="py-2 pe-3 u-num">
        {num(row.replied)}
        {percent(row.reply_rate)}
      </td>
      <td className="py-2 pe-3 u-num">
        {num(row.interested)}
        {percent(row.interest_rate)}
      </td>
      <td className="py-2 u-num">
        {num(row.won)}
        {percent(row.win_rate)}
      </td>
    </tr>
  );
}

/** «از پیام تا مشتری» + پیوند به لیدهای بی‌جواب. */
export default function ConversionCard({ data, finder }: { data: Dashboard["conversion"]; finder?: Record<string, unknown> }) {
  const silent = Number(finder?.silent ?? 0);
  return (
    <Card>
      <SectionTitle action={<Link to="/growth/finder/pipeline" className="text-xs">پایپ‌لاینِ فروش</Link>}>از پیام تا مشتری</SectionTitle>
      {data.total.contacted === 0 ? (
        <p className="py-6 text-center text-sm" style={{ color: "var(--text-3)" }}>
          هنوز به کسی پیام نداده‌اید؛ بعد از اولین پیام، اینجا می‌بینید چند نفر جواب داده‌اند.
        </p>
      ) : (
        <div className="overflow-x-auto" data-testid="conversion">
          <table className="w-full text-sm" style={{ color: "var(--text)" }}>
            <thead>
              <tr className="text-xs" style={{ color: "var(--text-3)" }}>
                {["کانال", "پیام گرفته", "جواب داده", "علاقه‌مند", "مشتری"].map((h) => (
                  <th key={h} className="pb-2 pe-3 text-start font-medium">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <Row label="همه" row={data.total} strong />
              {data.by_channel.map((c) => (
                <Row key={c.key} label={c.label} row={c} />
              ))}
            </tbody>
          </table>
          {data.total.contacted < data.min_sample && (
            <p className="mt-2 text-xs" style={{ color: "var(--text-3)" }}>
              درصد وقتی می‌آید که دست‌کم {fa(data.min_sample)} نفر پیام گرفته باشند؛ با تعدادِ کم، درصد گمراه می‌کند.
            </p>
          )}
        </div>
      )}
      {silent > 0 && (
        <p className="mt-3 text-sm" style={{ color: "var(--text-2)" }} data-testid="silent-leads">
          {num(silent)} نفر پیام گرفته‌اند و {fa(Number(finder?.silent_days ?? 3))} روز است خبری از آن‌ها نیست. <Link to="/growth/finder/pipeline">پیگیری کنید</Link>
        </p>
      )}
    </Card>
  );
}
