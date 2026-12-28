import { ImageResponse } from "next/og";
import { MODEL, PERSON } from "@/lib/pushes";
import { lines, project } from "@/lib/draw";

// The preview picture shown when someone shares a link to the site.
export const alt = "Schliff Labs. Skilled hands, turned into robot training data.";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function Image() {
  return new ImageResponse(
    <div style={{ width: "100%", height: "100%", background: "#13202a", color: "#fff", display: "flex", flexDirection: "column", justifyContent: "space-between", padding: 64 }}>
      <svg width="620" height="636" viewBox="0 0 800 820" style={{ position: "absolute", right: 0, top: 20 }}>
        <path d={lines(MODEL.map((push) => push.map(project)))} fill="none" stroke="#5d7482" strokeWidth="1.3" />
        <path d={lines(PERSON.map((push) => push.map(project)))} fill="none" stroke="#c6f35e" strokeWidth="5" />
      </svg>
      <div style={{ display: "flex", alignItems: "center", fontSize: 36 }}>
        <svg width="44" height="44" viewBox="0 0 18 18"><path d="M9 3 16.2 12.2 13.4 15H4.6L1.8 12.2Z" fill="#c6f35e" /></svg>
        <span style={{ marginLeft: 16 }}>Schliff Labs</span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", fontSize: 76, letterSpacing: -3, lineHeight: 1.05 }}>
        <span>Skilled hands,</span><span>turned into robot</span><span>training data.</span>
      </div>
    </div>,
    size,
  );
}
