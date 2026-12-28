/** کارهای سنگینِ وصله و جابه‌جایی؛ در Worker اجرا می‌شود و اگر Worker نبود همان‌جا */
import { contentAwareMove, editToOverlay, patchRegion } from "./blend";
import type { Mask, Rgba } from "./img";

export type EditJob =
  | { kind: "patch"; img: Rgba; sel: Mask; dx: number; dy: number; mode: "source" | "destination" }
  | { kind: "camove"; img: Rgba; sel: Mask; dx: number; dy: number; mode: "move" | "extend"; adapt: number };

export function runEdit(j: EditJob): Rgba {
  return editToOverlay(j.kind === "patch" ? patchRegion(j.img, j.sel, j.dx, j.dy, j.mode) : contentAwareMove(j.img, j.sel, j.dx, j.dy, j.mode, j.adapt));
}

export function runEditAsync(j: EditJob): Promise<Rgba> {
  return new Promise((resolve, reject) => {
    const here = () => {
      try {
        resolve(runEdit(j));
      } catch (e) {
        reject(e);
      }
    };
    let w: Worker;
    try {
      w = new Worker(new URL("./inpaint.worker.ts", import.meta.url), { type: "module" });
    } catch {
      window.setTimeout(here, 30);
      return;
    }
    w.onmessage = (e: MessageEvent<{ ok?: Rgba; error?: string }>) => {
      w.terminate();
      if (e.data.ok) resolve(e.data.ok);
      else reject(new Error(e.data.error || "محاسبه شکست خورد."));
    };
    w.onerror = () => {
      w.terminate();
      window.setTimeout(here, 30); // Worker بارگذاری نشد ⇒ در همین رشته
    };
    w.postMessage(j);
  });
}
