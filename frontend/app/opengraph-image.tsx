import { ImageResponse } from "next/og";

// The preview picture shown when someone shares a link to the site.
export const alt = "Schliff. From fog to signal.";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function Image() {
  return new ImageResponse(
    <div style={{ width: "100%", height: "100%", background: "#0a0b0d", color: "#f2f2f0", display: "flex", flexDirection: "column", justifyContent: "space-between", padding: 72 }}>
      <div style={{ display: "flex", alignItems: "center", fontSize: 36 }}>
        <svg width="48" height="48" viewBox="0 0 18 18"><path d="M9 3 16.2 12.2 13.4 15H4.6L1.8 12.2Z" fill="none" stroke="#c7f35e" strokeWidth="1.6" strokeLinejoin="round" /></svg>
        <span style={{ marginLeft: 16 }}>Schliff</span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", fontSize: 116, letterSpacing: -4, lineHeight: 1.05 }}>
        <span>From fog</span>
        <span style={{ display: "flex" }}>to&nbsp;<span style={{ color: "#c7f35e" }}>signal.</span></span>
      </div>
      <span style={{ fontSize: 32, color: "#9fa2a9" }}>Training-ready robot data, tested on a robot.</span>
    </div>,
    size,
  );
}
