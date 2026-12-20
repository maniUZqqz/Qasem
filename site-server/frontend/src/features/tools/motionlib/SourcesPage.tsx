/**
 * صفحهٔ «منابع و مجوزها»: هر منبعِ کتابخانه با مجوز و متنِ ذکرِ منبع، و فهرستِ «نیامده: مجوز» (AMASS، Mixamo، Bandai Namco …).
 * نمادهای اصلی: default SourcesPage().
 * وابسته به: components/ui.tsx، ./api، ./Shell.
 * استفاده می‌شود در: features/tools/motionlib/index.tsx.
 */

import { useEffect, useState } from "react";

import { errorMessage } from "../../../api/client";
import { Alert, Badge, Card, ErrorBox, Spinner } from "../../../components/ui";
import type { SourcesInfo } from "./api";
import { useMl } from "./Shell";

/** صفحهٔ «منابع و مجوزها». */
export default function SourcesPage() {
  const { api } = useMl();
  const [s, setS] = useState<SourcesInfo | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    api.sources().then(setS).catch((e) => setErr(errorMessage(e)));
  }, [api]);
  if (err) return <ErrorBox message={err} />;
  if (!s) return <Spinner />;
  return (
    <div className="ml-sources">
      <Alert tone="info" title="اصلِ کار">
        فقط حرکت‌ها و مدل‌هایی در کتابخانه‌اند که مجوزشان استفادهٔ تجاری و ساختنِ محصول را اجازه می‌دهد. مجوز و ذکرِ منبعِ هر کلیپ و مدل در صفحهٔ خودش هم دیده می‌شود؛ در خروجی‌ها (حرکتِ ساخته‌شده از چند کلیپ) ذکرِ منبعِ لازم حفظ می‌شود.
      </Alert>
      <h2 className="text-lg font-extrabold my-3">منبع‌های داخلِ کتابخانه</h2>
      <div className="ml-src-grid">
        {s.sources.map((x) => (
          <Card key={x.id}>
            <div className="ml-detail-head">
              <b>{x.name}</b>
              <Badge tone={s.licences[x.licence]?.attribution_required ? "warn" : "ok"}>{s.licences[x.licence]?.label ?? x.licence}</Badge>
            </div>
            <p>{x.note_fa}</p>
            {x.terms && (
              <blockquote className="ml-attrib" dir="ltr">
                «{x.terms}»
              </blockquote>
            )}
            {x.attribution && (
              <p className="ml-attrib" dir="ltr">
                {x.attribution}
              </p>
            )}
            {x.url && (
              <a href={x.url} target="_blank" rel="noreferrer" dir="ltr">
                {x.url}
              </a>
            )}
          </Card>
        ))}
      </div>
      <h2 className="text-lg font-extrabold my-3">نیامده: مجوز</h2>
      <Card>
        <ul className="ml-notincl">
          {s.not_included.map((x) => (
            <li key={x.name}>
              <b>{x.name}</b> — {x.reason_fa}
            </li>
          ))}
        </ul>
        <small className="ml-muted">{s.upload_notice}</small>
      </Card>
    </div>
  );
}
