/**
 * آزمونِ ریاضیِ «کتابخانهٔ حرکت» در مرورگر (features/tools/motionlib/runtime): بازهدف‌گیریِ NM-H22 ⇒ مدل با همان خروجیِ پایتون
 * (دادهٔ طلایی از tests/fixtures/gen_motionlib_golden.py)، بازکردنِ NM-Clip، جابه‌جاییِ پای جداشده، و اتصال به استخوان‌های three.
 *
 *   cd frontend && node_modules/.bin/esbuild tests/motionlib-runtime.test.ts --bundle --platform=node --format=esm --outfile=/tmp/motionlib-runtime.test.mjs
 *   node /tmp/motionlib-runtime.test.mjs
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";

import * as THREE from "three";

import { INDEX } from "../src/features/tools/motionlib/runtime/nmh22";
import { MotionPlayer, resolveRoles } from "../src/features/tools/motionlib/runtime/player";
import { poseFrame, prepare, qconj, qmul, qslerp, solveLocations, unpackClip, type Q4, type Rig, type V3 } from "../src/features/tools/motionlib/runtime/retarget";

// از پوشهٔ frontend اجرا می‌شود (بسته‌شده در /tmp است، پس نسبت به cwd می‌خوانیم)
const golden = JSON.parse(readFileSync(join(process.cwd(), "tests", "fixtures", "motionlib-golden.json"), "utf-8"));

type Result = { name: string; ok: boolean; err?: string };
const results: Result[] = [];

/** یک بررسی را اجرا و ثبت می‌کند. */
function check(name: string, fn: () => void) {
  try {
    fn();
    results.push({ name, ok: true });
  } catch (e) {
    results.push({ name, ok: false, err: String((e as Error).message ?? e) });
  }
}

/** زاویهٔ (درجه) میانِ دو چهارگان (حساس‌نبودن به علامت). */
function angle(a: Q4, b: Q4): number {
  const d = Math.min(1, Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]));
  return (2 * Math.acos(d) * 180) / Math.PI;
}

const dist = (a: V3, b: V3) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

for (const key of ["A", "B"] as const) {
  const g = golden[key];
  const rig: Rig = { names: g.rig.names, parent: g.rig.parent, pos: g.rig.pos, rot: g.rig.rot, ends: Object.fromEntries(Object.entries(g.rig.ends).map(([k, v]) => [Number(k), v as V3])) };
  const clip = unpackClip(g.clip);
  const prep = prepare(rig, g.roles);

  check(`${key}: unpackClip — ۲۲ استخوان، فریم‌ها و fps`, () => {
    assert.equal(clip.rot[0].length, 22);
    assert.ok(clip.frames > 60);
    assert.equal(clip.fps, 30);
  });

  check(`${key}: استخوان‌های جداشده با پایتون یکی است`, () => {
    assert.deepEqual([...prep.solved].filter((i) => i !== g.roles.hips).sort((a, b) => a - b), g.detached);
  });

  for (const ex of g.expect) {
    check(`${key}: فریمِ ${ex.frame} — چرخشِ جهانیِ هر استخوان با پایتون برابر است (< ۰٫۰۵°)`, () => {
      const res = poseFrame(prep, clip.rot[ex.frame], clip.root[ex.frame]);
      let worst = 0;
      res.G.forEach((q, i) => {
        worst = Math.max(worst, angle(q, ex.G[i]));
      });
      assert.ok(worst < 0.05, `worst=${worst}`);
      assert.ok(dist(res.hips, ex.hips) < 1e-3, `hips ${res.hips} vs ${ex.hips}`);
      for (const [k, v] of Object.entries(ex.joint)) assert.ok(dist(res.joint.get(Number(k)) as V3, v as V3) < 1e-3, `joint ${k}`);
    });
    check(`${key}: فریمِ ${ex.frame} — جابه‌جاییِ لگن/جداشده‌ها (solveLocations) با پایتون برابر است`, () => {
      const res = poseFrame(prep, clip.rot[ex.frame], clip.root[ex.frame]);
      const locs = solveLocations(prep, res);
      assert.deepEqual([...locs.keys()].sort((a, b) => a - b), Object.keys(ex.locs).map(Number).sort((a, b) => a - b));
      for (const [k, v] of Object.entries(ex.locs)) assert.ok(dist(locs.get(Number(k)) as V3, v as V3) < 1e-3, `loc ${k}`);
    });
  }

  check(`${key}: MotionPlayer ⇒ استخوان‌های three دقیقاً به ژستِ مرجع می‌رسند (جهتِ جهانی و جای لگن/پای جداشده)`, () => {
    // سلسله‌مراتبِ three از روی Rig (چرخش و جای محلی از استراحتِ جهانی)
    const root = new THREE.Group();
    const bones: THREE.Bone[] = rig.names.map((n) => {
      const b = new THREE.Bone();
      b.name = n;
      return b;
    });
    rig.names.forEach((_, i) => {
      const p = rig.parent[i];
      const R = rig.rot[i] as Q4;
      if (p < 0) {
        root.add(bones[i]);
        bones[i].position.set(...(rig.pos[i] as [number, number, number]));
        bones[i].quaternion.set(R[0], R[1], R[2], R[3]);
      } else {
        bones[p].add(bones[i]);
        const rp = rig.rot[p] as Q4;
        const lq = qmul(qconj(rp), R);
        const off = new THREE.Vector3(rig.pos[i][0] - rig.pos[p][0], rig.pos[i][1] - rig.pos[p][1], rig.pos[i][2] - rig.pos[p][2]).applyQuaternion(new THREE.Quaternion(rp[0], rp[1], rp[2], rp[3]).invert());
        bones[i].position.copy(off);
        bones[i].quaternion.set(lq[0], lq[1], lq[2], lq[3]);
      }
    });
    root.updateMatrixWorld(true);
    const boneMap: Record<string, string> = {};
    for (const [role, idx] of Object.entries(g.roles as Record<string, number>)) boneMap[role] = rig.names[idx];
    const player = new MotionPlayer(root, bones, rig, boneMap);
    const ex = g.expect[1];
    player.applyPose(clip.rot[ex.frame], clip.root[ex.frame]);
    root.updateMatrixWorld(true);
    const q = new THREE.Quaternion();
    const p = new THREE.Vector3();
    for (const [role, idx] of Object.entries(g.roles as Record<string, number>)) {
      bones[idx].getWorldQuaternion(q);
      assert.ok(angle([q.x, q.y, q.z, q.w], ex.G[idx]) < 0.05, `${role}: ${angle([q.x, q.y, q.z, q.w], ex.G[idx])}`);
    }
    // لگن و پای جداشده باید روی جای مطلوب بنشینند
    for (const i of [g.roles.hips, ...g.detached]) {
      bones[i].getWorldPosition(p);
      const want = i === g.roles.hips ? ex.hips : ex.joint[String(i)];
      assert.ok(dist([p.x, p.y, p.z], want) < 1e-3, `pos ${rig.names[i]}: ${[p.x, p.y, p.z]} vs ${want}`);
    }
  });
}

check("resolveRoles: نامِ «Wrist.L» در bone_map با استخوانِ پاک‌شدهٔ three («WristL») جفت می‌شود", () => {
  const names = ["Hips", "WristL", "mixamorigHead", "Foot_L"];
  const roles = resolveRoles(names, { hips: "Hips", leftHand: "Wrist.L", head: "mixamorig:Head", leftFoot: "Foot L", bogus: "Hips", rightHand: "Nope" });
  assert.deepEqual(roles, { hips: 0, leftHand: 1, head: 2, leftFoot: 3 });
});

check("qslerp: دو سر و کوتاه‌ترین مسیر", () => {
  const a: Q4 = [0, 0, 0, 1];
  const b: Q4 = [0, 0, Math.sin(Math.PI / 4), Math.cos(Math.PI / 4)];
  assert.ok(angle(qslerp(a, b, 0), a) < 1e-9);
  assert.ok(angle(qslerp(a, [-b[0], -b[1], -b[2], -b[3]], 1), b) < 1e-9);
  assert.ok(Math.abs(angle(qslerp(a, b, 0.5), a) - 45) < 1e-6);
});

check("unpackClip: ورودیِ خراب با پیامِ فارسی رد می‌شود", () => {
  for (const bad of [{}, { format: "nmclip", skeleton: "other" }, { format: "nmclip", skeleton: "nmh22", frames: 3, rot: "AAAA", root: "AAAA" }]) {
    assert.throws(() => unpackClip(bad as never), /کلیپ|خراب/);
  }
});

check("نام‌های استخوان: INDEX کامل است", () => {
  assert.equal(Object.keys(INDEX).length, 22);
  assert.equal(INDEX["hips"], 0);
});

let failed = 0;
for (const r of results) {
  console.log(`${r.ok ? "OK  " : "FAIL"} ${r.name}${r.err ? "\n     → " + r.err : ""}`);
  if (!r.ok) failed++;
}
console.log(`\n${results.length - failed}/${results.length} passed`);
process.exit(failed ? 1 : 0);
