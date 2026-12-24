import { ImageResponse } from "next/og";

// The preview picture shown when someone shares a link to the site.
export const alt = "Schliff Labs. Train only on what works.";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function Image() {
  return new ImageResponse(
    <div style={{ width: "100%", height: "100%", background: "#f2f1ec", color: "#0d0e10", display: "flex", flexDirection: "column", justifyContent: "space-between", padding: 72 }}>
      <span style={{ fontSize: 40 }}>Schliff Labs</span>
      <div style={{ display: "flex", flexDirection: "column", fontSize: 128, letterSpacing: -3, lineHeight: 1 }}>
        <span>Train only on</span>
        <span>what works.</span>
      </div>
      <span style={{ fontSize: 34, color: "#5b5f60" }}>Independent checks for robot training data.</span>
    </div>,
    size,
  );
}
