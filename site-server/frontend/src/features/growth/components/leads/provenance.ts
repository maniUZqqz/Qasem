/**
 * تجزیهٔ منشأ (`manual`/`csv:…`/`extract:…`) به متنِ قابل‌نمایش.
 * نمادهای اصلی: parseRef()، provenanceLabel()، contactSourceText().
 * وابسته به: features/growth/format.ts، features/growth/types.ts.
 * استفاده می‌شود در: features/growth/components/leads/ContactsTab.tsx،
 * features/growth/components/leads/InfoTab.tsx.
 */

import { faDateTime, sourceText } from "../../format";
import type { Provenance, SourceInfo } from "../../types";

/** `manual` / `csv:<file>:<row>` / `extract:<run>` -> a SourceInfo (the same split the server does). */
export function parseRef(ref: string | undefined | null): SourceInfo {
  if (!ref || ref === "manual") return { kind: "manual" };
  if (ref.startsWith("csv:")) {
    const rest = ref.slice(4);
    const cut = rest.lastIndexOf(":");
    const file = cut >= 0 ? rest.slice(0, cut) : rest;
    const row = cut >= 0 ? Number(rest.slice(cut + 1)) : NaN;
    return { kind: "csv", file, row: Number.isFinite(row) ? row : null };
  }
  if (ref.startsWith("osm:")) {
    const object = ref.slice(4);
    return { kind: "osm", object, url: `https://www.openstreetmap.org/${object}` };
  }
  if (ref.startsWith("search:")) {
    const rest = ref.slice(7);
    const cut = rest.indexOf(":");
    return { kind: "search", provider: cut >= 0 ? rest.slice(0, cut) : rest, host: cut >= 0 ? rest.slice(cut + 1) : "" };
  }
  if (ref.startsWith("extract:")) {
    const run = Number(ref.slice(8));
    return { kind: "extract", run: Number.isFinite(run) ? run : null };
  }
  return { kind: "other", ref };
}

/** The text of a provenance chip for one field, or "" when we have no record. */
export function provenanceLabel(prov: Provenance | undefined, field: string): { text: string; title: string } {
  const entry = prov?.[field];
  if (!entry) return { text: "", title: "" };
  return { text: sourceText(parseRef(entry.source)), title: `ثبت‌شده در ${faDateTime(entry.at)}` };
}

/**
 * تابع «contactSourceText»: متنِ منبعِ مخاطب.
 * ورودی: ref: string.
 * خروجی: string.
 */
export function contactSourceText(ref: string): string {
  return sourceText(parseRef(ref));
}
