import { ImageResponse } from "next/og";

// The preview picture shown when someone shares a link to the site.
export const alt = "Schliff Labs. Expert demonstrations, refined for robot learning.";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function Image() {
  return new ImageResponse(
    <div style={{ width: "100%", height: "100%", background: "#08090a", color: "#ededef", display: "flex", flexDirection: "column", justifyContent: "space-between", padding: 72 }}>
      <div style={{ display: "flex", alignItems: "center", fontSize: 36, fontWeight: 600 }}>
        <svg width="44" height="44" viewBox="0 0 18 18"><path d="M9 3 16.2 12.2 13.4 15H4.6L1.8 12.2Z" fill="none" stroke="#c6f35e" strokeWidth="1.5" strokeLinejoin="round" /></svg>
        <span style={{ marginLeft: 16 }}>Schliff Labs</span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", fontSize: 92, fontWeight: 600, letterSpacing: -4, lineHeight: 1.04 }}>
        <span>Expert demonstrations,</span>
        <div style={{ display: "flex" }}><span style={{ color: "#c6f35e" }}>refined</span><span style={{ marginLeft: 24 }}>for robot learning.</span></div>
      </div>
      <span style={{ fontSize: 32, color: "#8b8e96" }}>We record skilled workers and clean the robot data you already have.</span>
    </div>,
    size,
  );
}
