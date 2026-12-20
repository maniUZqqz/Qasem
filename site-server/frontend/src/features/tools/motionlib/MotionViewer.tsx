/**
 * نمایشگرِ سه‌بعدیِ حرکت: مدلِ انتخاب‌شده + کلیپِ انتخاب‌شده، با بازهدف‌گیریِ زنده در مرورگر (three.js / react-three-fiber).
 *
 * مدل با JWT ِ پنل از `/motionlib/models/<slug>/glb/` گرفته می‌شود؛ رنگ/قدِ «سازندهٔ شخصیت» روی مواد و مقیاس اعمال می‌شود؛
 * کلیپ (NM-Clip) روی استخوان‌ها نشانده می‌شود (runtime/player.ts) و لایهٔ «طبیعی‌ساز» (نفس، ریزحرکت، نگاه) اختیاری است.
 * نمادهای اصلی: default MotionViewer، useClipData().
 * وابسته به: three، @react-three/fiber، @react-three/drei، ./runtime/player، ./runtime/retarget، api/client.ts.
 * استفاده می‌شود در: LibraryPage.tsx، ModelsPage.tsx، MotionBuilderPage.tsx.
 */

import { OrbitControls } from "@react-three/drei";
import { Canvas, useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

import { api, errorMessage } from "../../../api/client";
import { Spinner } from "../../../components/ui";
import type { BuildParams, Model } from "./api";
import { DEFAULT_NATURAL, MotionPlayer, applyBuildParams, buildRigFromObject, type NaturalOptions } from "./runtime/player";
import { unpackClip, type Clip as RtClip } from "./runtime/retarget";

const clipCache = new Map<string, RtClip>();

/** هوکِ بارگذاریِ دادهٔ کلیپ (با کَش). data = نشانیِ `clip.data`؛ نبودنِ آدرس ⇒ null. */
export function useClipData(dataUrl: string | null | undefined): { clip: RtClip | null; error: string | null; loading: boolean } {
  const [state, setState] = useState<{ clip: RtClip | null; error: string | null; loading: boolean }>({ clip: null, error: null, loading: false });
  useEffect(() => {
    if (!dataUrl) {
      setState({ clip: null, error: null, loading: false });
      return;
    }
    const hit = clipCache.get(dataUrl);
    if (hit) {
      setState({ clip: hit, error: null, loading: false });
      return;
    }
    let dead = false;
    setState((s) => ({ ...s, loading: true, error: null }));
    api
      .get(dataUrl.replace(/^\/api\/v1/, ""))
      .then((r) => {
        const c = unpackClip(r.data);
        clipCache.set(dataUrl, c);
        if (!dead) setState({ clip: c, error: null, loading: false });
      })
      .catch((e) => !dead && setState({ clip: null, error: errorMessage(e), loading: false }));
    return () => {
      dead = true;
    };
  }, [dataUrl]);
  return state;
}

type CharProps = {
  glbUrl: string;
  boneMap: Record<string, string>;
  build: BuildParams | null;
  clip: RtClip | null;
  natural: NaturalOptions;
  speed: number;
  playing: boolean;
  loop: boolean;
  onStatus: (s: { loading: boolean; error: string | null; mapped: boolean }) => void;
};

/** خودِ شخصیت داخلِ Canvas. */
function Character({ glbUrl, boneMap, build, clip, natural, speed, playing, loop, onStatus }: CharProps) {
  const [scene, setScene] = useState<THREE.Object3D | null>(null);
  const playerRef = useRef<MotionPlayer | null>(null);
  const buildKey = JSON.stringify(build ?? null);

  useEffect(() => {
    let dead = false;
    onStatus({ loading: true, error: null, mapped: false });
    api
      .get<ArrayBuffer>(glbUrl.replace(/^\/api\/v1/, ""), { responseType: "arraybuffer" })
      .then(
        (r) =>
          new Promise<THREE.Object3D>((resolve, reject) => {
            new GLTFLoader().parse(r.data, "", (g) => resolve(g.scene), reject);
          }),
      )
      .then((root) => {
        if (dead) return;
        applyBuildParams(root, build);
        // قدِ ۱٫۷۵ و ایستاده روی زمین (پیش از ساختنِ rig تا مختصاتِ جهانیِ استخوان‌ها درست باشد)
        root.updateMatrixWorld(true);
        const box = new THREE.Box3().setFromObject(root);
        const h = Math.max(box.max.y - box.min.y, 1e-3);
        const holder = new THREE.Group();
        holder.add(root);
        root.scale.multiplyScalar(1.75 / h);
        holder.updateMatrixWorld(true);
        const b2 = new THREE.Box3().setFromObject(root);
        root.position.set(-(b2.min.x + b2.max.x) / 2, -b2.min.y, -(b2.min.z + b2.max.z) / 2);
        holder.updateMatrixWorld(true);
        root.traverse((o) => {
          if ((o as THREE.SkinnedMesh).isSkinnedMesh) o.frustumCulled = false;
        });
        const info = buildRigFromObject(root);
        let mapped = false;
        let rigError: string | null = null; // خطای نگاشت (مثلاً استخوانِ لازم نیست) — مدل نمایش داده می‌شود و پیام می‌ماند
        playerRef.current = null;
        if (info) {
          try {
            playerRef.current = new MotionPlayer(root, info.bones, info.rig, boneMap);
            mapped = true;
          } catch (e) {
            rigError = errorMessage(e);
          }
        }
        setScene(holder);
        onStatus({ loading: false, error: rigError, mapped });
      })
      .catch((e) => !dead && onStatus({ loading: false, error: errorMessage(e), mapped: false }));
    return () => {
      dead = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [glbUrl, buildKey, JSON.stringify(boneMap)]);

  useEffect(() => {
    const p = playerRef.current;
    if (p) p.setClip(clip, 0.3);
  }, [clip, scene]);

  useEffect(() => {
    const p = playerRef.current;
    if (!p) return;
    p.speed = speed;
    p.playing = playing;
    p.loop = loop;
    p.natural = natural;
  }, [speed, playing, loop, natural, scene]);

  useFrame((_, dt) => {
    playerRef.current?.update(Math.min(dt, 0.05));
  });

  return scene ? <primitive object={scene} /> : null;
}

/**
 * کامپوننت «MotionViewer»: مدل + کلیپ روی یک بوم.
 * ورودی‌ها: model (ردیفِ مدل)، clip (کلیپِ بازشده)، natural، speed، playing، loop، height.
 */
export default function MotionViewer({
  model,
  clip,
  natural = DEFAULT_NATURAL,
  speed = 1,
  playing = true,
  loop = true,
  height = 420,
  lookAtPointer = false,
}: {
  model: Model | null;
  clip: RtClip | null;
  natural?: NaturalOptions;
  speed?: number;
  playing?: boolean;
  loop?: boolean;
  height?: number;
  lookAtPointer?: boolean;
}) {
  const [status, setStatus] = useState<{ loading: boolean; error: string | null; mapped: boolean }>({ loading: false, error: null, mapped: false });
  const [pointer, setPointer] = useState<[number, number] | null>(null);
  const nat = useMemo<NaturalOptions>(() => {
    if (lookAtPointer && pointer) return { ...natural, lookAt: [pointer[0] * 1.2, 1.55 + pointer[1] * 0.5, 1.6] };
    return natural;
  }, [natural, lookAtPointer, pointer]);

  if (!model || !model.glb) {
    return (
      <div className="ml-viewer ml-viewer-empty" style={{ height }}>
        مدلی برای نمایش انتخاب نشده است.
      </div>
    );
  }
  return (
    <div
      className="ml-viewer"
      style={{ height }}
      dir="ltr"
      onPointerMove={(e) => {
        const r = (e.currentTarget as HTMLDivElement).getBoundingClientRect();
        setPointer([((e.clientX - r.left) / r.width) * 2 - 1, -(((e.clientY - r.top) / r.height) * 2 - 1)]);
      }}
      onPointerLeave={() => setPointer(null)}
    >
      <Canvas camera={{ position: [0, 1.15, 3.4], fov: 38 }} dpr={[1, 1.6]}>
        <color attach="background" args={["#e9edf2"]} />
        <ambientLight intensity={0.9} />
        <directionalLight position={[2, 4, 3]} intensity={1.6} />
        <directionalLight position={[-3, 2, -2]} intensity={0.5} />
        <gridHelper args={[8, 16, "#b6bec9", "#cfd5dd"]} />
        <Character
          glbUrl={model.glb}
          boneMap={model.bone_map ?? {}}
          build={model.kind === "built" ? model.build_params ?? null : null}
          clip={clip}
          natural={nat}
          speed={speed}
          playing={playing}
          loop={loop}
          onStatus={setStatus}
        />
        <OrbitControls target={[0, 0.95, 0]} enablePan={false} minDistance={1.6} maxDistance={7} />
      </Canvas>
      {status.loading && (
        <div className="ml-viewer-note">
          <Spinner size={18} /> در حال بارگذاریِ مدل…
        </div>
      )}
      {status.error && <div className="ml-viewer-note ml-viewer-bad">{status.error}</div>}
      {!status.loading && !status.error && !status.mapped && <div className="ml-viewer-note">اسکلتِ این مدل برای حرکت شناخته نشد؛ فقط نمایش.</div>}
    </div>
  );
}
