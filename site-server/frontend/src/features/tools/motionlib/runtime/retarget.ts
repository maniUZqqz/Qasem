/**
 * بازهدف‌گیریِ کلیپِ NM-H22 روی هر مدلِ انسان‌نما در مرورگر — همان ریاضیِ processing/motionlib_core/retarget.py (بدونِ وابستگی به three).
 *
 * ایده: «قابِ بدن» W (محورهای مدل ⇒ محورهای NM-H22)، «قابِ استخوان» F از جهتِ استراحت، و
 *   G_مدل = D · F_کلیپ · F_مدل⁻¹ · R_مدل   (D = چرخشِ جهانیِ کلیپ نسبت به ژستِ T).
 * استخوانِ نگاشت‌نشده با والدش می‌آید؛ لگن و استخوان‌های «جداشده» (پای IKِ بعضی مدل‌ها) جابه‌جایی می‌گیرند (solveLocations).
 *
 * نمادهای اصلی: type Q4، type V3، type Rig، prepare()، poseFrame()، solveLocations()، canonicalFk()، unpackClip()،
 * qmul، qconj، qrot، qslerp.
 * وابسته به: ./nmh22.
 * استفاده می‌شود در: features/tools/motionlib/runtime/player.ts، features/tools/motionlib/MotionViewer.tsx.
 */

import { BONES, DIR_CHILD, HIPS_HEIGHT, INDEX, LEG_LENGTH, NB, PARENT, REST_DIR, REST_OFFSET } from "./nmh22";

export type Q4 = [number, number, number, number];
export type V3 = [number, number, number];
type M3 = number[][];

/** توصیفِ اسکلتِ یک مدل در ژستِ استراحت (فضای جهانیِ صحنه). */
export type Rig = {
  names: string[];
  parent: number[];
  pos: V3[];
  rot: Q4[];
  /** انتهایِ استخوان‌های بی‌فرزند (بردارِ جهانی)؛ اختیاری */
  ends?: Record<number, V3>;
};

// ───────────────────────── چهارگان و ماتریس

/** ضربِ هامیلتون a∘b. */
export function qmul(a: Q4, b: Q4): Q4 {
  const [ax, ay, az, aw] = a;
  const [bx, by, bz, bw] = b;
  return [
    aw * bx + ax * bw + ay * bz - az * by,
    aw * by - ax * bz + ay * bw + az * bx,
    aw * bz + ax * by - ay * bx + az * bw,
    aw * bw - ax * bx - ay * by - az * bz,
  ];
}

/** مزدوج (= وارون). */
export function qconj(q: Q4): Q4 {
  return [-q[0], -q[1], -q[2], q[3]];
}

/** یکه‌کردن. */
export function qnorm(q: Q4): Q4 {
  const n = Math.hypot(q[0], q[1], q[2], q[3]) || 1;
  return [q[0] / n, q[1] / n, q[2] / n, q[3] / n];
}

/** چرخاندنِ بردار. */
export function qrot(q: Q4, v: V3): V3 {
  const [x, y, z, w] = q;
  const tx = 2 * (y * v[2] - z * v[1]);
  const ty = 2 * (z * v[0] - x * v[2]);
  const tz = 2 * (x * v[1] - y * v[0]);
  return [
    v[0] + w * tx + (y * tz - z * ty),
    v[1] + w * ty + (z * tx - x * tz),
    v[2] + w * tz + (x * ty - y * tx),
  ];
}

/** درون‌یابیِ کروی (کوتاه‌ترین مسیر). */
export function qslerp(a: Q4, b: Q4, t: number): Q4 {
  let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];
  const bb: Q4 = d < 0 ? [-b[0], -b[1], -b[2], -b[3]] : b;
  d = Math.min(1, Math.abs(d));
  const th = Math.acos(d);
  const s = Math.sin(th);
  if (s < 1e-6) return qnorm([a[0] * (1 - t) + bb[0] * t, a[1] * (1 - t) + bb[1] * t, a[2] * (1 - t) + bb[2] * t, a[3] * (1 - t) + bb[3] * t]);
  const w1 = Math.sin((1 - t) * th) / s;
  const w2 = Math.sin(t * th) / s;
  return qnorm([a[0] * w1 + bb[0] * w2, a[1] * w1 + bb[1] * w2, a[2] * w1 + bb[2] * w2, a[3] * w1 + bb[3] * w2]);
}

/** ماتریسِ چرخش ⇒ چهارگان (Shepperd). */
export function qFromMat(m: M3): Q4 {
  const tr = m[0][0] + m[1][1] + m[2][2];
  let q: Q4;
  if (tr > 0) {
    const s = Math.sqrt(tr + 1) * 2;
    q = [(m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, 0.25 * s];
  } else if (m[0][0] > m[1][1] && m[0][0] > m[2][2]) {
    const s = Math.sqrt(1 + m[0][0] - m[1][1] - m[2][2]) * 2;
    q = [0.25 * s, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s, (m[2][1] - m[1][2]) / s];
  } else if (m[1][1] > m[2][2]) {
    const s = Math.sqrt(1 + m[1][1] - m[0][0] - m[2][2]) * 2;
    q = [(m[0][1] + m[1][0]) / s, 0.25 * s, (m[1][2] + m[2][1]) / s, (m[0][2] - m[2][0]) / s];
  } else {
    const s = Math.sqrt(1 + m[2][2] - m[0][0] - m[1][1]) * 2;
    q = [(m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, 0.25 * s, (m[1][0] - m[0][1]) / s];
  }
  return qnorm(q);
}

function mmul(a: M3, b: M3): M3 {
  return [0, 1, 2].map((i) => [0, 1, 2].map((j) => a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j]));
}

function mT(a: M3): M3 {
  return [0, 1, 2].map((i) => [0, 1, 2].map((j) => a[j][i]));
}

const norm = (v: V3): V3 => {
  const n = Math.hypot(v[0], v[1], v[2]) || 1;
  return [v[0] / n, v[1] / n, v[2] / n];
};
const dot = (a: V3, b: V3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const sub = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const add = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const scl = (a: V3, k: number): V3 => [a[0] * k, a[1] * k, a[2] * k];
const matv = (m: M3, v: V3): V3 => [dot(m[0] as V3, v), dot(m[1] as V3, v), dot(m[2] as V3, v)];

/** قابِ استخوان از جهت d و بردارِ مرجع: ستون‌ها = [d، مرجعِ عمود، حاصل‌ضرب]. */
function frameOf(d: V3, ref: V3): M3 {
  const f = norm(d);
  let u: V3 = sub(ref, scl(f, dot(ref, f)));
  if (Math.hypot(u[0], u[1], u[2]) < 1e-6) {
    // مرجعِ موازی: یک محورِ دلخواهِ عمود
    const ax: V3 = Math.abs(f[0]) <= Math.abs(f[1]) && Math.abs(f[0]) <= Math.abs(f[2]) ? [1, 0, 0] : Math.abs(f[1]) <= Math.abs(f[2]) ? [0, 1, 0] : [0, 0, 1];
    u = sub(ax, scl(f, dot(ax, f)));
  }
  u = norm(u);
  const s = cross(u, f);
  // ستونی: m[r][c]
  return [
    [f[0], u[0], s[0]],
    [f[1], u[1], s[1]],
    [f[2], u[2], s[2]],
  ];
}

const FOOT = new Set(["leftFoot", "rightFoot", "leftToes", "rightToes"]);

function refFor(b: number): V3 {
  return FOOT.has(BONES[b]) ? [0, 1, 0] : [0, 0, 1];
}

// ───────────────────────── کلیپ

/** NM-Clip بازشده. rot[f][b] = چهارگانِ محلیِ استخوانِ b؛ root[f] = جای لگن (متر). */
export type Clip = { fps: number; frames: number; rot: Q4[][]; root: V3[]; meta: Record<string, unknown> };

/** JSONِ NM-Clip ( base64: چرخش‌ها int16 و ریشه float32 ) ⇒ Clip. خطا: Error با پیامِ فارسی. */
export function unpackClip(d: { format?: string; skeleton?: string; frames?: number; fps?: number; rot?: string; root?: string; meta?: Record<string, unknown> }): Clip {
  if (!d || d.format !== "nmclip" || d.skeleton !== "nmh22") throw new Error("این فایل کلیپِ NM نیست.");
  const n = d.frames ?? 0;
  const b64 = (s: string) => {
    const bin = atob(s);
    const u = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
    return u.buffer;
  };
  let q: Int16Array;
  let r: Float32Array;
  try {
    q = new Int16Array(b64(d.rot ?? ""));
    r = new Float32Array(b64(d.root ?? ""));
  } catch {
    throw new Error("دادهٔ کلیپ خراب است.");
  }
  if (n < 1 || q.length !== n * NB * 4 || r.length !== n * 3) throw new Error("دادهٔ کلیپ خراب است.");
  const rot: Q4[][] = [];
  const root: V3[] = [];
  for (let f = 0; f < n; f++) {
    const row: Q4[] = [];
    for (let b = 0; b < NB; b++) {
      const o = (f * NB + b) * 4;
      row.push(qnorm([q[o] / 32767, q[o + 1] / 32767, q[o + 2] / 32767, q[o + 3] / 32767]));
    }
    rot.push(row);
    root.push([r[f * 3], r[f * 3 + 1], r[f * 3 + 2]]);
  }
  return { fps: d.fps ?? 30, frames: n, rot, root, meta: d.meta ?? {} };
}

/** سینماتیکِ مستقیمِ اسکلتِ NM-H22 برای یک فریم ⇒ [چرخشِ جهانی، جای جهانی]. */
export function canonicalFk(rot: Q4[], root: V3): [Q4[], V3[]] {
  const g: Q4[] = new Array(NB);
  const p: V3[] = new Array(NB);
  for (let i = 0; i < NB; i++) {
    const par = PARENT[i];
    if (par < 0) {
      g[i] = rot[i];
      p[i] = root;
    } else {
      g[i] = qmul(g[par], rot[i]);
      p[i] = add(p[par], qrot(g[par], REST_OFFSET[i] as V3));
    }
  }
  return [g, p];
}

// ───────────────────────── آماده‌سازیِ مدل

/** حاصلِ prepare(): همه‌چیزِ ثابتِ یک مدل (نسبت به کلیپ). */
export type Prep = {
  rig: Rig;
  /** نقش (نامِ NM-H22) ⇒ نمایهٔ استخوانِ مدل */
  roles: Record<string, number>;
  /** W (سطرها = side، up، fwd) */
  W: M3;
  qW: Q4;
  /** چرخشِ استراحت در فضای NM-H22 */
  restC: Q4[];
  /** K هر نقشِ نگاشت‌شده: نمایهٔ NM-H22 ⇒ چهارگان */
  K: Map<number, Q4>;
  scale: number;
  hipsRestC: V3;
  /** استخوان‌هایی که جابه‌جایی می‌گیرند (لگن + جداشده‌ها) */
  solved: Set<number>;
  order: number[];
  depth: number[];
};

function depthsOf(rig: Rig): number[] {
  const d = new Array(rig.names.length).fill(0);
  for (let i = 0; i < d.length; i++) {
    let p = rig.parent[i];
    let k = 0;
    while (p >= 0) {
      k++;
      p = rig.parent[p];
    }
    d[i] = k;
  }
  return d;
}

/** مدل + نگاشتِ نقش‌ها ⇒ Prep. خطا: Error اگر نقش‌های لازم نباشد. */
export function prepare(rig: Rig, roles: Record<string, number>): Prep {
  for (const need of ["hips", "head", "leftUpperLeg", "rightUpperLeg", "leftUpperArm", "rightUpperArm", "leftFoot"]) {
    if (!(need in roles)) throw new Error("نگاشتِ استخوانِ «" + need + "» نیست.");
  }
  const P = rig.pos;
  const top = "neck" in roles ? roles["neck"] : roles["head"];
  let up = norm(sub(P[top], P[roles["hips"]]));
  let side = add(sub(P[roles["leftUpperLeg"]], P[roles["rightUpperLeg"]]), sub(P[roles["leftUpperArm"]], P[roles["rightUpperArm"]]));
  side = sub(side, scl(up, dot(side, up)));
  side = norm(side);
  const fwd = cross(side, up);
  const W: M3 = [side, up, fwd];
  const qW = qFromMat(W);
  const posC = P.map((p) => matv(W, p));
  const restC = rig.rot.map((r) => qmul(qmul(qW, r), qconj(qW)));
  const endsC: Record<number, V3> = {};
  for (const [k, v] of Object.entries(rig.ends ?? {})) endsC[Number(k)] = matv(W, v);
  const dirs = new Map<number, V3>();
  for (const [name, j] of Object.entries(roles)) {
    const b = INDEX[name];
    const ch = DIR_CHILD[b];
    let v: V3 | null = null;
    const childName = ch !== null ? BONES[ch] : null;
    if (childName && childName in roles) v = sub(posC[roles[childName]], posC[j]);
    else if (ch !== null && (name.endsWith("LowerArm") || name.endsWith("LowerLeg"))) {
      const kids: number[] = [];
      rig.parent.forEach((pp, i) => {
        if (pp === j && !/pole|target|ik/i.test(rig.names[i]) && !rig.names[i].toLowerCase().endsWith("_end")) kids.push(i);
      });
      if (kids.length) {
        const m = kids.reduce<V3>((a, k) => add(a, posC[k]), [0, 0, 0]);
        v = sub(scl(m, 1 / kids.length), posC[j]);
      }
    } else if (ch === null && j in endsC) v = endsC[j];
    if (v && Math.hypot(v[0], v[1], v[2]) > 1e-9) dirs.set(b, norm(v));
  }
  const K = new Map<number, Q4>();
  dirs.forEach((dm, b) => {
    const FA = frameOf(REST_DIR[b] as V3, refFor(b));
    const FB = frameOf(dm, refFor(b));
    K.set(b, qFromMat(mmul(FA, mT(FB))));
  });
  // طولِ پا ⇒ مقیاس
  const leg = (s: string) =>
    s + "UpperLeg" in roles && s + "LowerLeg" in roles && s + "Foot" in roles
      ? Math.hypot(...sub(posC[roles[s + "LowerLeg"]], posC[roles[s + "UpperLeg"]])) + Math.hypot(...sub(posC[roles[s + "Foot"]], posC[roles[s + "LowerLeg"]]))
      : null;
  const legs = ["left", "right"].map(leg).filter((x): x is number => x !== null);
  const legLen = legs.length ? legs.reduce((a, b) => a + b, 0) / legs.length : LEG_LENGTH;
  const depth = depthsOf(rig);
  const order = rig.names.map((_, i) => i).sort((a, b) => depth[a] - depth[b]);
  // استخوان‌های جداشده
  const mapped = new Set(Object.values(roles));
  const nearest = (i: number): number | null => {
    let p = rig.parent[i];
    while (p >= 0) {
      if (mapped.has(p)) return p;
      p = rig.parent[p];
    }
    return null;
  };
  const solved = new Set<number>([roles["hips"]]);
  for (const [name, j] of Object.entries(roles)) {
    if (name === "hips") continue;
    let pb = PARENT[INDEX[name]];
    let exp: number | null = null;
    while (pb >= 0) {
      if (BONES[pb] in roles) {
        exp = roles[BONES[pb]];
        break;
      }
      pb = PARENT[pb];
    }
    if (exp !== nearest(j)) solved.add(j);
  }
  return { rig, roles, W, qW, restC, K, scale: legLen / LEG_LENGTH, hipsRestC: posC[roles["hips"]], solved, order, depth };
}

// ───────────────────────── یک فریم

/** حاصلِ یک فریم: G = چرخشِ جهانیِ هر استخوانِ مدل، hips = جای لگن، joint = جای مطلوبِ مفصل‌های نگاشت‌شده. */
export type PoseResult = { G: Q4[]; hips: V3; joint: Map<number, V3> };

/** کلیپ (یک فریم: چرخش‌های محلی + ریشه) را روی مدل می‌نشاند (فضای جهانیِ مدل). */
export function poseFrame(prep: Prep, rot: Q4[], root: V3): PoseResult {
  const { rig, roles, qW, restC, K } = prep;
  const [gc, pc] = canonicalFk(rot, root);
  const G: Q4[] = rig.rot.map((r) => r);
  const qWi = qconj(qW);
  const mapped = new Set<number>();
  for (const [name, j] of Object.entries(roles)) {
    const b = INDEX[name];
    mapped.add(j);
    let gcm = gc[b];
    const k = K.get(b);
    if (k) gcm = qmul(gcm, k);
    gcm = qmul(gcm, restC[j]);
    G[j] = qnorm(qmul(qmul(qWi, gcm), qW));
  }
  for (const i of prep.order) {
    const p = rig.parent[i];
    if (!mapped.has(i) && p >= 0) G[i] = qnorm(qmul(qmul(G[p], qconj(rig.rot[p])), rig.rot[i]));
  }
  const hipsB = INDEX["hips"];
  const ws = (v: V3): V3 => matv(mT(prep.W), v);
  const hipsOff = sub(pc[hipsB], [0, HIPS_HEIGHT, 0]);
  const hipsC = add(prep.hipsRestC, scl(hipsOff, prep.scale));
  const hips = ws(hipsC);
  const joint = new Map<number, V3>();
  for (const [name, j] of Object.entries(roles)) {
    const b = INDEX[name];
    joint.set(j, add(hips, ws(scl(sub(pc[b], pc[hipsB]), prep.scale))));
  }
  return { G, hips, joint };
}

/** جابه‌جاییِ محلی (قابِ استراحتِ خودِ استخوان) برای لگن و استخوان‌های جداشده؛ واحد = فضای جهانیِ مدل. */
export function solveLocations(prep: Prep, res: PoseResult): Map<number, V3> {
  const { rig, roles } = prep;
  const pos: V3[] = new Array(rig.names.length);
  const out = new Map<number, V3>();
  for (const i of prep.order) {
    const p = rig.parent[i];
    let base: V3;
    let frame: Q4;
    if (p < 0) {
      base = rig.pos[i];
      frame = rig.rot[i];
    } else {
      const d = qmul(res.G[p], qconj(rig.rot[p]));
      base = add(pos[p], qrot(d, sub(rig.pos[i], rig.pos[p])));
      frame = qmul(d, rig.rot[i]);
    }
    if (prep.solved.has(i)) {
      const want = i === roles["hips"] ? res.hips : (res.joint.get(i) as V3);
      out.set(i, qrot(qconj(frame), sub(want, base)));
      pos[i] = want;
    } else pos[i] = base;
  }
  return out;
}
