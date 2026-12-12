import type { CaptionStyle } from "@composition/types";

const SAMPLE = ["ȚINE-MĂ", "APROAPE"];

/** 9:16 preview on void with one sample line; the first word in the highlight colour. Plain HTML/CSS,
 *  same font files as the render, scaled from the 1080 px frame. */
export function CaptionPreview({ style, size, background }: { style: CaptionStyle; size: number; background?: string }) {
  const frameWidth = 216; // px; 1080 / 5
  const fontPx = (size * frameWidth) / 1080;
  return (
    <div
      className="relative aspect-[9/16] w-[216px] shrink-0 overflow-hidden rounded-xl border border-subtle bg-void"
      style={background ? { backgroundImage: `url(${background})`, backgroundSize: "cover" } : undefined}
    >
      <div
        className="absolute inset-x-3 flex flex-wrap justify-center gap-x-[0.25em] text-center uppercase leading-tight"
        style={{ top: "68%", fontFamily: `"${style.font}"`, fontSize: fontPx }}
      >
        {SAMPLE.map((w, i) => (
          <span
            key={w}
            data-testid={`preview-word-${i}`}
            style={{
              color: i === 0 ? style.highlight : style.text,
              WebkitTextStroke: `${(6.5 * frameWidth) / 1080}px ${style.outline}`,
              paintOrder: "stroke fill",
            }}
          >
            {w}
          </span>
        ))}
      </div>
    </div>
  );
}
