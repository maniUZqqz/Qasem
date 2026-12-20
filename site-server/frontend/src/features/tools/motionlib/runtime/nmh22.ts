/**
 * ثابت‌های اسکلتِ مشترکِ NM-H22 (۲۲ استخوانِ VRM) — از processing/motionlib_core/skeleton.py ساخته شده؛ با آن یکی نگه دارید
 * (آزمونِ tests/motionlib-runtime.test.mjs هم‌خوانیِ ریاضیِ این ماژول با پایتون را می‌سنجد).
 * نمادهای اصلی: BONES، INDEX، PARENT، REST_OFFSET، REST_DIR، DIR_CHILD، END_DIR، HIPS_HEIGHT، LEG_LENGTH، HEIGHT.
 */

export const BONES: string[] = ["hips", "spine", "chest", "upperChest", "neck", "head", "leftShoulder", "leftUpperArm", "leftLowerArm", "leftHand", "rightShoulder", "rightUpperArm", "rightLowerArm", "rightHand", "leftUpperLeg", "leftLowerLeg", "leftFoot", "leftToes", "rightUpperLeg", "rightLowerLeg", "rightFoot", "rightToes"];
export const INDEX: Record<string, number> = Object.fromEntries(BONES.map((b, i) => [b, i]));
export const NB = BONES.length;
/** والدِ هر استخوان (−۱ = ریشه). */
export const PARENT: number[] = [-1, 0, 1, 2, 3, 4, 3, 6, 7, 8, 3, 10, 11, 12, 0, 14, 15, 16, 0, 18, 19, 20];
/** جابه‌جاییِ استراحتِ هر استخوان نسبت به والد (متر؛ چپِ شخصیت = +X، بالا = +Y، جلو = +Z). */
export const REST_OFFSET: number[][] = [[0.0, 0.95, 0.0], [0.0, 0.1, 0.0], [0.0, 0.12, 0.0], [0.0, 0.12, 0.0], [0.0, 0.14, 0.0], [0.0, 0.1, 0.0], [0.03, 0.1, 0.0], [0.12, 0.0, 0.0], [0.28, 0.0, 0.0], [0.26, 0.0, 0.0], [-0.03, 0.1, 0.0], [-0.12, 0.0, 0.0], [-0.28, 0.0, 0.0], [-0.26, 0.0, 0.0], [0.09, -0.04, 0.0], [0.0, -0.42, 0.0], [0.0, -0.42, 0.0], [0.0, -0.04, 0.14], [-0.09, -0.04, 0.0], [0.0, -0.42, 0.0], [0.0, -0.42, 0.0], [0.0, -0.04, 0.14]];
/** جهتِ یکهٔ استخوان در ژستِ T. */
export const REST_DIR: number[][] = [[0.0, 1.0, 0.0], [0.0, 1.0, 0.0], [0.0, 1.0, 0.0], [0.0, 1.0, 0.0], [0.0, 1.0, 0.0], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 0.0, 0.0], [-1.0, 0.0, 0.0], [-1.0, 0.0, 0.0], [-1.0, 0.0, 0.0], [-1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, -1.0, 0.0], [0.0, -0.274721, 0.961524], [0.0, 0.0, 1.0], [0.0, -1.0, 0.0], [0.0, -1.0, 0.0], [0.0, -0.274721, 0.961524], [0.0, 0.0, 1.0]];
/** استخوانِ جهت‌دهنده (فرزند) برای هر استخوان؛ null = از END_DIR. */
export const DIR_CHILD: (number | null)[] = [1, 2, 3, 4, 5, null, 7, 8, 9, null, 11, 12, 13, null, 15, 16, 17, null, 19, 20, 21, null];
export const HIPS_HEIGHT = 0.95;
export const LEG_LENGTH = 0.84;
export const HEIGHT = 1.73;
