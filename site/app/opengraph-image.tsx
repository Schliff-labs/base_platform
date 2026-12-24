import { ImageResponse } from "next/og";

// The preview picture shown when someone shares a link to the site.
export const alt = "Schliff Labs. Train only on what works.";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function Image() {
  return new ImageResponse(
    <div style={{ width: "100%", height: "100%", background: "#f2f1ec", color: "#0d0e10", display: "flex", flexDirection: "column", justifyContent: "space-between", padding: 72 }}>
      <div style={{ display: "flex", alignItems: "center", fontSize: 40 }}>
        <svg width="48" height="48" viewBox="0 0 18 18"><path d="M9 3 16.2 12.2 13.4 15H4.6L1.8 12.2Z" fill="none" stroke="#0d0e10" strokeWidth="1.5" strokeLinejoin="round" /></svg>
        <span style={{ marginLeft: 16 }}>Schliff Labs</span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", fontSize: 128, letterSpacing: -3, lineHeight: 1 }}>
        <span>Train only on</span>
        <span>what works.</span>
      </div>
      <span style={{ fontSize: 34, color: "#5b5f60" }}>Independent checks for robot training data.</span>
    </div>,
    size,
  );
}
