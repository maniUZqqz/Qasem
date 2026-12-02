/**
 * آیکونِ سایت (ساخته‌شده هم‌رنگِ پالت).
 * نمادهای اصلی: runtime، size، contentType، default Icon().
 * توسط فریم‌ورک Next.js بر پایهٔ نامِ فایل/مسیر بارگذاری می‌شود (import مستقیم ندارد).
 */

import { readFileSync } from "node:fs";
import { join } from "node:path";

import { ImageResponse } from "next/og";

/**
 * ثابتِ رشته‌ای «runtime»: زمان اجرا.
 */
export const runtime = "nodejs";

/**
 * ثابت «size»: اندازه.
 * کلیدها: width، height.
 */
export const size = { width: 512, height: 512 };

/**
 * ثابتِ رشته‌ای «contentType»: نوعِ محتوا.
 */
export const contentType = "image/png";

/**
 * تابع «font»: قلم.
 * ورودی: name: string.
 * خروجی: نتیجهٔ readFileSync().
 */
const font = (name: string) =>
  readFileSync(join(process.cwd(), "assets", name));

/** Generated so the mark stays in step with the site palette. */
export default function Icon() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          background: "linear-gradient(135deg, #4f46e5, #c084fc 60%, #f472b6)",
          color: "#fff",
          fontSize: 300,
          fontWeight: 800,
          fontFamily: "Vazirmatn",
        }}
      >
        N
      </div>
    ),
    {
      ...size,
      fonts: [
        { name: "Vazirmatn", data: font("Vazirmatn-Bold.ttf"), weight: 700, style: "normal" },
        { name: "Vazirmatn", data: font("Vazirmatn-Regular.ttf"), weight: 400, style: "normal" },
      ],
    },
  );
}
