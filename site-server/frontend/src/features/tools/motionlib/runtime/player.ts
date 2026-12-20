/**
 * پخش‌کنندهٔ حرکت روی یک مدلِ three.js — بازهدف‌گیریِ NM-H22 ⇒ استخوان‌های مدل + لایهٔ «طبیعی‌ساز».
 *
 * ویژگی‌ها: پخشِ حلقه‌ای/تک‌باره با سرعت، کراس‌فید (هم‌آمیزی) هنگامِ عوض‌کردنِ کلیپ، نفس و ریزحرکت، نگاهِ سر به یک نقطه، و
 * جابه‌جاییِ لگن/پای جداشده (solveLocations). ریاضی در ./retarget.ts (همانِ پایتون) است؛ این فایل فقط به گره‌های three وصل می‌کند.
 *
 * نمادهای اصلی: class MotionPlayer، type NaturalOptions، buildRigFromObject()، resolveRoles()، applyBuildParams()، BUILD_ROLES.
 * وابسته به: three، ./nmh22، ./retarget.
 * استفاده می‌شود در: features/tools/motionlib/MotionViewer.tsx.
 */

import * as THREE from "three";

import { INDEX } from "./nmh22";
import { Clip, Prep, Q4, V3, canonicalFk, poseFrame, prepare, qconj, qmul, qnorm, qrot, qslerp, solveLocations, type Rig } from "./retarget";

/** گزینه‌های لایهٔ طبیعی‌ساز. */
export type NaturalOptions = {
  /** نفسِ ستون فقرات */
  breathing: boolean;
  /** قدرتِ ریزحرکتِ سر و دست‌ها (۰ = خاموش) */
  micro: number;
  /** نگاه به یک نقطه در فضای NM-H22 (متر)؛ null = خاموش */
  lookAt: V3 | null;
};

export const DEFAULT_NATURAL: NaturalOptions = { breathing: true, micro: 0.5, lookAt: null };

/** استخوان‌های three یک شیء (SkinnedMeshِ اول) به‌همراه توصیفِ استراحتِ آن‌ها (در ژستِ bind). */
export function buildRigFromObject(root: THREE.Object3D): { bones: THREE.Bone[]; rig: Rig } | null {
  let skin: THREE.SkinnedMesh | null = null;
  root.traverse((o) => {
    if (!skin && (o as THREE.SkinnedMesh).isSkinnedMesh) skin = o as THREE.SkinnedMesh;
  });
  if (!skin) return null;
  const sk = (skin as THREE.SkinnedMesh).skeleton;
  sk.pose(); // ژستِ bind (واردکننده ممکن است ژستِ پیش‌فرضِ گره‌ها را گذاشته باشد)
  root.updateMatrixWorld(true);
  const bones = sk.bones.slice();
  const idx = new Map(bones.map((b, i) => [b, i]));
  const pos: V3[] = [];
  const rot: Q4[] = [];
  const parent: number[] = [];
  const ends: Record<number, V3> = {};
  const tmpP = new THREE.Vector3();
  const tmpQ = new THREE.Quaternion();
  bones.forEach((b, i) => {
    b.getWorldPosition(tmpP);
    b.getWorldQuaternion(tmpQ);
    pos.push([tmpP.x, tmpP.y, tmpP.z]);
    rot.push([tmpQ.x, tmpQ.y, tmpQ.z, tmpQ.w]);
    parent.push(b.parent && idx.has(b.parent as THREE.Bone) ? (idx.get(b.parent as THREE.Bone) as number) : -1);
  });
  bones.forEach((b, i) => {
    const kids = bones.filter((k) => k.parent === b);
    if (!kids.length) {
      // انتهای استخوانِ بی‌فرزند: امتدادِ جهتِ والد (برای سر/پنجه/دست)
      const p = parent[i];
      if (p >= 0) ends[i] = [pos[i][0] - pos[p][0], pos[i][1] - pos[p][1], pos[i][2] - pos[p][2]];
    }
  });
  return { bones, rig: { names: bones.map((b) => b.name), parent, pos, rot, ends } };
}

/**
 * نقش‌های NM-H22 ⇐ شمارهٔ استخوان در rig.
 * ورودی: نام‌های استخوانِ three و bone_map ِ سرور (نقش ⇐ نامِ استخوان در فایل). خروجی: {نقش: شماره}.
 * GLTFLoader نام‌ها را با PropertyBinding.sanitizeNodeName پاک می‌کند («Wrist.L» ⇐ «WristL»، «mixamorig:Hips» ⇐ «mixamorigHips»)
 * پس هر نام هم عیناً و هم به شکلِ پاک‌شده جست‌وجو می‌شود.
 */
export function resolveRoles(names: string[], boneMap: Record<string, string>): Record<string, number> {
  const byName = new Map<string, number>();
  names.forEach((n, i) => {
    if (!byName.has(n)) byName.set(n, i);
  });
  names.forEach((n, i) => {
    const s = THREE.PropertyBinding.sanitizeNodeName(n);
    if (!byName.has(s)) byName.set(s, i);
  });
  const roles: Record<string, number> = {};
  for (const [k, v] of Object.entries(boneMap ?? {})) {
    if (!(k in INDEX) || typeof v !== "string") continue;
    const i = byName.get(v) ?? byName.get(THREE.PropertyBinding.sanitizeNodeName(v));
    if (i !== undefined) roles[k] = i;
  }
  return roles;
}

/** نقشِ رنگ ⇐ الگوی نامِ ماده (همانِ backend/apps/motionlib/builder.py: MATERIAL_ROLES). */
export const BUILD_ROLES: Record<string, RegExp> = {
  skin: /^skin(_darker)?$/,
  hair: /^(hair|hairbase)$/,
  eyes: /^eyes?$/,
  top: /^(shirt|suit|dress|jacket|lightjacket|tanktop|white)$/,
  bottom: /^pants$/,
  shoes: /^(shoes|socks|black)$/,
  accent: /^(tie|details|tietexture)$/,
};

/** پارامترهای سازندهٔ شخصیت را روی مدل اعمال می‌کند (رنگِ مواد به نقش، و مقیاسِ قد). مواد کلون می‌شوند. */
export function applyBuildParams(root: THREE.Object3D, params: { colors?: Record<string, string>; height_scale?: number } | null) {
  if (!params) return;
  const seen = new Map<THREE.Material, THREE.Material>();
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    const mats = Array.isArray(m.material) ? m.material : [m.material];
    const out = mats.map((mat) => {
      const base = (mat.name || "").split(".")[0].toLowerCase();
      const role = Object.entries(BUILD_ROLES).find(([, rx]) => rx.test(base));
      const col = role && params.colors ? params.colors[role[0]] : undefined;
      if (!col) return mat;
      let cl = seen.get(mat);
      if (!cl) {
        cl = mat.clone();
        (cl as THREE.MeshStandardMaterial).color?.set(col);
        seen.set(mat, cl);
      }
      return cl;
    });
    m.material = Array.isArray(m.material) ? out : out[0];
  });
  if (params.height_scale && params.height_scale !== 1) root.scale.multiplyScalar(params.height_scale);
}

const hash = (s: string) => {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return (h >>> 0) / 4294967295;
};

/** نویزِ نرم و قطعی (جمعِ چند سینوس) در [−۱، ۱]. */
function noise(t: number, seed: number): number {
  return (Math.sin(t * 0.7 + seed * 6.28) + 0.6 * Math.sin(t * 1.7 + seed * 12.5) + 0.3 * Math.sin(t * 3.3 + seed * 3.1)) / 1.9;
}

function eulerQ(x: number, y: number, z: number): Q4 {
  const d = Math.PI / 180;
  const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(x * d, y * d, z * d, "ZYX"));
  return [q.x, q.y, q.z, q.w];
}

/** پخش‌کنندهٔ حرکت روی یک مدل. */
export class MotionPlayer {
  prep: Prep;
  bones: THREE.Bone[];
  clip: Clip | null = null;
  prev: { clip: Clip; t: number } | null = null;
  blend = { t: 0, dur: 0 };
  t = 0;
  speed = 1;
  playing = true;
  loop = true;
  natural: NaturalOptions = { ...DEFAULT_NATURAL };
  private topParentQ: Map<number, THREE.Quaternion> = new Map();
  private root: THREE.Object3D;

  constructor(root: THREE.Object3D, bones: THREE.Bone[], rig: Rig, boneMap: Record<string, string>) {
    const roles = resolveRoles(rig.names, boneMap);
    this.prep = prepare(rig, roles);
    this.bones = bones;
    this.root = root;
    bones.forEach((b, i) => {
      if (rig.parent[i] < 0 && b.parent) {
        const q = new THREE.Quaternion();
        b.parent.getWorldQuaternion(q);
        this.topParentQ.set(i, q);
      }
    });
  }

  /** کلیپ را عوض می‌کند؛ blend ثانیه کراس‌فید از کلیپِ قبلی. */
  setClip(clip: Clip | null, blend = 0.3, keepTime = false) {
    if (this.clip && clip && blend > 0) {
      this.prev = { clip: this.clip, t: this.t };
      this.blend = { t: 0, dur: blend };
    } else this.prev = null;
    this.clip = clip;
    if (!keepTime) this.t = 0;
  }

  private sample(clip: Clip, t: number): [Q4[], V3] {
    const f = Math.max(0, t) * clip.fps;
    const n = clip.frames;
    let i0 = Math.floor(f);
    let a = f - i0;
    if (this.loop) i0 = ((i0 % n) + n) % n;
    else if (i0 >= n - 1) {
      i0 = n - 1;
      a = 0;
    }
    const i1 = this.loop ? (i0 + 1) % n : Math.min(i0 + 1, n - 1);
    const r0 = clip.rot[i0];
    const r1 = clip.rot[i1];
    const rot = r0.map((q, b) => qslerp(q, r1[b], a));
    const p0 = clip.root[i0];
    const p1 = clip.root[i1];
    // جابه‌جاییِ افقیِ ریشه درجا (دوربین ثابت)؛ ارتفاع حفظ می‌شود
    return [rot, [0, p0[1] * (1 - a) + p1[1] * a, 0]];
  }

  /** لایه‌های طبیعی‌ساز را روی چرخش‌های NM-H22 می‌نشاند. */
  private layers(rot: Q4[], time: number, root: V3): Q4[] {
    const out = rot.map((q) => q);
    const nat = this.natural;
    if (nat.breathing) {
      const b = Math.sin(time * 2 * Math.PI * 0.24);
      for (const [name, w] of [["spine", 0.5], ["chest", 1.0], ["upperChest", 0.8]] as const) out[INDEX[name]] = qmul(out[INDEX[name]], eulerQ(-1.1 * w * b, 0, 0));
    }
    if (nat.micro > 0) {
      const s = nat.micro;
      const spec: Record<string, [number, number, number]> = { head: [1.2, 1.6, 0.5], neck: [0.5, 0.7, 0.3], chest: [0.4, 0.5, 0.4], leftUpperArm: [0.7, 0.3, 0.7], rightUpperArm: [0.7, 0.3, 0.7], leftHand: [1, 0.8, 1], rightHand: [1, 0.8, 1] };
      for (const [name, [ax, ay, az]] of Object.entries(spec)) {
        const h = hash(name);
        out[INDEX[name]] = qmul(out[INDEX[name]], eulerQ(s * ax * noise(time, h), s * ay * noise(time + 7, h), s * az * noise(time + 13, h)));
      }
    }
    if (nat.lookAt) {
      const [g, p] = canonicalFk(out, root);
      const uc = INDEX["upperChest"];
      const hd = INDEX["head"];
      const d: V3 = [nat.lookAt[0] - p[hd][0], nat.lookAt[1] - p[hd][1], nat.lookAt[2] - p[hd][2]];
      const dl = qrot(qconj(g[uc]), d);
      const clamp = (x: number, m: number) => Math.max(-m, Math.min(m, x));
      const yaw = clamp((Math.atan2(dl[0], dl[2]) * 180) / Math.PI, 70);
      const pitch = clamp((Math.atan2(-dl[1], Math.hypot(dl[0], dl[2])) * 180) / Math.PI, 35);
      for (const [name, k] of [["neck", 0.4], ["head", 0.6]] as const) out[INDEX[name]] = qmul(qmul(eulerQ(0, yaw * k, 0), eulerQ(pitch * k, 0, 0)), out[INDEX[name]]);
    }
    return out.map((q) => qnorm(q));
  }

  /** زمان را جلو می‌برد و ژست را روی استخوان‌ها می‌نشاند. */
  update(dt: number) {
    if (!this.clip) return;
    if (this.playing) {
      this.t += dt * this.speed;
      const dur = this.clip.frames / this.clip.fps;
      if (!this.loop && this.t > dur - 1 / this.clip.fps) this.t = dur - 1 / this.clip.fps;
      if (this.prev) this.prev.t += dt * this.speed;
      if (this.prev) {
        this.blend.t += dt;
        if (this.blend.t >= this.blend.dur) this.prev = null;
      }
    }
    let [rot, root] = this.sample(this.clip, this.t);
    if (this.prev) {
      const [r0, p0] = this.sample(this.prev.clip, this.prev.t);
      const w = Math.min(1, this.blend.t / Math.max(this.blend.dur, 1e-6));
      const s = w * w * (3 - 2 * w);
      rot = rot.map((q, b) => qslerp(r0[b], q, s));
      root = [0, p0[1] * (1 - s) + root[1] * s, 0];
    }
    rot = this.layers(rot, this.t, root);
    this.applyPose(rot, root);
  }

  /** ژستِ NM-H22 را روی استخوان‌های مدل می‌گذارد (چرخشِ محلی و جابه‌جاییِ استخوان‌های حل‌شده). */
  applyPose(rot: Q4[], root: V3) {
    const prep = this.prep;
    const res = poseFrame(prep, rot, root);
    const locs = solveLocations(prep, res);
    const rig = prep.rig;
    const tmp = new THREE.Quaternion();
    for (const i of prep.order) {
      const b = this.bones[i];
      const p = rig.parent[i];
      const G = res.G[i];
      if (p >= 0) {
        const l = qmul(qconj(res.G[p]), G);
        b.quaternion.set(l[0], l[1], l[2], l[3]);
      } else {
        const pq = this.topParentQ.get(i);
        if (pq) {
          tmp.copy(pq).invert();
          const l = qmul([tmp.x, tmp.y, tmp.z, tmp.w], G);
          b.quaternion.set(l[0], l[1], l[2], l[3]);
        } else b.quaternion.set(G[0], G[1], G[2], G[3]);
      }
      if (locs.has(i) && b.parent) {
        b.parent.updateWorldMatrix(true, false);
        const want = (res.joint.get(i) ?? res.hips) as V3;
        const w = i === prep.roles["hips"] ? res.hips : want;
        const v = b.parent.worldToLocal(new THREE.Vector3(w[0], w[1], w[2]));
        b.position.copy(v);
      }
      b.updateMatrix();
      b.updateMatrixWorld(true);
    }
  }
}
