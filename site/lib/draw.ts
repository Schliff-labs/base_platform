import type { Step } from "@/lib/pushes";

type Point = readonly [x: number, y: number, ...rest: number[]];

const f = (n: number) => String(Math.round(n * 10) / 10);

/** Many lines as one SVG path. */
export const lines = (all: readonly (readonly Point[])[]) => all.map((line) => `M${line.map(([x, y]) => `${f(x)} ${f(y)}`).join("L")}`).join("");

/** Many dots as one SVG path. Needs round line caps: the line width is the size of the dots. */
export const dots = (all: readonly Point[]) => all.map(([x, y]) => `M${f(x)} ${f(y)}h0`).join("");

/** The table seen from the side in perspective. Height is the time left, so every push runs down into the goal. */
const TURN = (-138 * Math.PI) / 180, TILT = (22 * Math.PI) / 180;
const DISTANCE = 62, SCALE = 33, CM_PER_SECOND = 2.35;
export const SCENE = { width: 800, height: 820, x: 480, y: 689 };

export function project([x, y, left]: Step): Point {
  const side = x * Math.cos(TURN) + y * Math.sin(TURN), back = x * Math.sin(TURN) - y * Math.cos(TURN);
  const up = left * CM_PER_SECOND;
  const near = (DISTANCE / (DISTANCE + back * Math.cos(TILT) - up * Math.sin(TILT))) * SCALE;
  return [SCENE.x + side * near, SCENE.y - (up * Math.cos(TILT) + back * Math.sin(TILT)) * near];
}

/** A flat circle around the goal. */
export const circle = (radius: number): Point[] =>
  Array.from({ length: 49 }, (_, i) => project([radius * Math.cos((i * Math.PI) / 24), radius * Math.sin((i * Math.PI) / 24), 0]));

/** Lines on the table every 5 cm. */
export const floor = (): Point[][] => {
  const reach = 50, steps = Array.from({ length: 21 }, (_, i) => -reach + i * 5);
  return steps.flatMap((a) => [
    [-reach, 0, reach].map((b) => project([a, b, 0])),
    [-reach, 0, reach].map((b) => project([b, a, 0])),
  ]);
};
