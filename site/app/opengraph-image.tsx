import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { ImageResponse } from "next/og";

// The preview picture shown when someone shares a link to the site.
export const alt = "Schliff Labs. Skilled hands, turned into robot training data.";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default async function Image() {
  const strands = await readFile(join(process.cwd(), "pictures/preview.jpg"), "base64");
  return new ImageResponse(
    <div style={{ width: "100%", height: "100%", background: "#13202a", color: "#fff", display: "flex", flexDirection: "column", justifyContent: "space-between", padding: 56 }}>
      {/* eslint-disable-next-line @next/next/no-img-element, jsx-a11y/alt-text */}
      <img src={`data:image/jpeg;base64,${strands}`} width={1200} height={630} style={{ position: "absolute", left: 0, top: 0 }} />
      <div style={{ display: "flex", alignItems: "center", fontSize: 34 }}>
        <svg width="42" height="42" viewBox="0 0 18 18"><path d="M9 3 16.2 12.2 13.4 15H4.6L1.8 12.2Z" fill="#c6f35e" /></svg>
        <span style={{ marginLeft: 16 }}>Schliff Labs</span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", fontSize: 72, letterSpacing: -3, lineHeight: 1.05, position: "absolute", left: 56, top: 130 }}>
        <span>Skilled hands, turned</span><span>into robot training data.</span>
      </div>
    </div>,
    size,
  );
}
