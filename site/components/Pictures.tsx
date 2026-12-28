import { MODEL, PERSON, RAW } from "@/lib/pushes";
import { SCENE, circle, dots, floor, lines, project } from "@/lib/draw";

const LAST = PERSON.length - 1; // the push that went wrong and was corrected

/** All pushes in perspective, running down into the goal. */
export function Hero() {
  const person = PERSON.map((push) => push.map(project)), model = MODEL.map((push) => push.map(project));
  return (
    <svg className="hero-picture" viewBox={`0 0 ${SCENE.width} ${SCENE.height}`} fill="none" strokeLinejoin="round" strokeLinecap="round" role="img"
      aria-label="Five pushes by a person and 200 by the trained model, all running down into one goal">
      <path d={lines(floor())} stroke="#22343f" />
      <path d={lines(PERSON.map((push) => push.map(([x, y]) => project([x, y, 0]))))} stroke="var(--lime)" strokeWidth={1.5} opacity={0.35} />
      <path d={lines(model)} stroke="#8fa6b3" strokeWidth={1.1} opacity={0.55} />
      <path d={dots(model.map((push) => push[0]))} stroke="#a9bcc6" strokeWidth={4.8} opacity={0.8} />
      <path d={lines(person)} stroke="var(--lime)" strokeWidth={3.6} />
      <path d={dots(person.map((push) => push[0]))} stroke="var(--lime)" strokeWidth={12} />
      <path d={lines([circle(3)])} stroke="#fff" strokeWidth={1.5} />
      <path d={lines([circle(1)])} fill="#fff" />
    </svg>
  );
}

/** What the phone saw: bent and shifted paths. */
export function RawPaths() {
  const all = RAW.flat(), xs = all.map(([x]) => x), ys = all.map(([, y]) => y);
  const [left, top] = [Math.min(...xs) - 60, Math.min(...ys) - 60];
  return (
    <svg viewBox={`${left} ${top} ${Math.max(...xs) - left + 60} ${Math.max(...ys) - top + 60}`} fill="none" strokeLinejoin="round" strokeLinecap="round" role="img"
      aria-label="The five paths as the phone saw them, bent by the moving camera">
      <path d={lines(RAW)} stroke="#8c9aa3" strokeWidth={3} />
      <path d={dots(RAW.flatMap((push) => push.filter((_, i) => i % 3 === 0)))} stroke="var(--ink)" strokeWidth={10} />
    </svg>
  );
}

/** The same paths after refining, in centimetres. */
export function CleanPaths() {
  const xs = [-20, -15, -10, -5, 0, 5, 10], ys = [-5, 0, 5, 10, 15, 20];
  const others = PERSON.slice(0, LAST), corrected = [PERSON[LAST]];
  return (
    <svg viewBox="-23 -6.5 35 31.5" fill="none" strokeLinejoin="round" strokeLinecap="round" role="img" aria-label="The same five paths in centimetres around the goal">
      <path d={lines([...xs.map((x) => [[x, -5], [x, 20]] as const), ...ys.map((y) => [[-20, y], [10, y]] as const)])} stroke="#263a47" strokeWidth={0.06} />
      <g fill="#9db0bb" fontSize={1.15}>
        {xs.map((x) => <text key={x} x={x} y={22} textAnchor="middle">{Math.abs(x)}</text>)}
        {ys.map((y) => <text key={y} x={-20.8} y={y + 0.4} textAnchor="end">{Math.abs(y)}</text>)}
        <text x={10} y={23.6} textAnchor="end">cm from the goal</text>
      </g>
      <circle r={3} stroke="#fff" strokeWidth={0.14} /><circle r={0.5} fill="#fff" />
      <path d={lines(others)} stroke="#9db0bb" strokeWidth={0.24} /><path d={dots(others.map((push) => push[0]))} stroke="#9db0bb" strokeWidth={0.84} />
      <path d={lines(corrected)} stroke="var(--lime)" strokeWidth={0.34} /><path d={dots(corrected.map((push) => push[0]))} stroke="var(--lime)" strokeWidth={1.1} />
    </svg>
  );
}

/** The trained policy's pushes from above. */
export function ModelPaths() {
  return (
    <svg viewBox="-19.5 -7 28 28" fill="none" stroke="var(--ink)" strokeLinejoin="round" strokeLinecap="round" role="img" aria-label="200 virtual pushes from above, all ending at the goal">
      <circle r={3} strokeWidth={0.14} />
      <path d={lines(MODEL)} strokeWidth={0.09} opacity={0.6} /><path d={dots(MODEL.map((push) => push[0]))} strokeWidth={0.48} />
      <circle r={0.6} fill="#fff" stroke="none" />
    </svg>
  );
}
