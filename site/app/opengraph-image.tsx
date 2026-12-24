import { ImageResponse } from "next/og";

// The preview picture shown when someone shares a link to the site.
export const alt = "Schliff Labs. Know which robot data makes your robot better.";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function Image() {
  return new ImageResponse(
    <div style={{ width: "100%", height: "100%", background: "#08090a", color: "#ededef", display: "flex", flexDirection: "column", justifyContent: "space-between", padding: 72 }}>
      <div style={{ display: "flex", alignItems: "center", fontSize: 36, fontWeight: 600 }}>
        <div style={{ width: 28, height: 28, borderRadius: 8, background: "#c6f35e", marginRight: 16 }} />
        <span>Schliff</span><span style={{ color: "#8b8e96", marginLeft: 10 }}>Labs</span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", fontSize: 92, fontWeight: 600, letterSpacing: -4, lineHeight: 1.04 }}>
        <span>Know which robot data</span>
        <div style={{ display: "flex" }}><span>makes your robot</span><span style={{ color: "#c6f35e", marginLeft: 22 }}>better.</span></div>
      </div>
      <span style={{ fontSize: 32, color: "#8b8e96" }}>Independent checks for robot training data.</span>
    </div>,
    size,
  );
}
