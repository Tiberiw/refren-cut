// Noise built once per render worker and reused every frame (per-frame feTurbulence over 1920×1080 is far too slow
// on the CPU). Grain: a tile of hashed white noise (the spec's hash13), shifted to a new offset every frame. Haze: a
// small smooth fBm image for the stage-1 drift. All deterministic.

function hash13(x: number, y: number, z: number): number {
  let px = (x * 0.1031) % 1, py = (y * 0.1031) % 1, pz = (z * 0.1031) % 1;
  const d = px * (pz + 31.32) + py * (py + 31.32) + pz * (px + 31.32);
  px += d; py += d; pz += d;
  const v = ((px + py) * pz) % 1;
  return v < 0 ? v + 1 : v;
}

/** size×size RGBA grey white noise in [0, 255]. */
export function noiseTileBytes(size: number, seed: number): Uint8ClampedArray<ArrayBuffer> {
  const buf = new Uint8ClampedArray(new ArrayBuffer(size * size * 4));
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const v = Math.floor(hash13(x + 0.5, y + 0.5, seed + 0.37) * 256);
      const i = (y * size + x) * 4;
      buf[i] = buf[i + 1] = buf[i + 2] = v;
      buf[i + 3] = 255;
    }
  return buf;
}

/** Where frame N's grain tile starts: a pure hash of the frame. */
export function grainOffset(frame: number, size: number): [number, number] {
  return [Math.floor(hash13(frame + 0.5, 7.1, 3.3) * size), Math.floor(hash13(2.9, frame + 0.5, 5.7) * size)];
}

function valueNoise(x: number, y: number, seed: number): number {
  const xi = Math.floor(x), yi = Math.floor(y), fx = x - xi, fy = y - yi;
  const s = (t: number) => t * t * (3 - 2 * t);
  const h = (a: number, b: number) => hash13(a + 0.5, b + 0.5, seed + 0.5);
  const top = h(xi, yi) + (h(xi + 1, yi) - h(xi, yi)) * s(fx);
  const bot = h(xi, yi + 1) + (h(xi + 1, yi + 1) - h(xi, yi + 1)) * s(fx);
  return top + (bot - top) * s(fy);
}

/** w×h RGBA fBm (4 octaves of value noise), grey, for the atmospheric drift. */
export function fbmBytes(w: number, h: number, seed: number): Uint8ClampedArray<ArrayBuffer> {
  const buf = new Uint8ClampedArray(new ArrayBuffer(w * h * 4));
  for (let y = 0; y < h; y++)
    for (let x = 0; x < w; x++) {
      let v = 0, amp = 0.5, f = 1 / 48;
      for (let o = 0; o < 4; o++) { v += amp * valueNoise(x * f, y * f, seed + o * 17); amp /= 2; f *= 2; }
      const i = (y * w + x) * 4;
      buf[i] = buf[i + 1] = buf[i + 2] = Math.round((v / 0.9375) * 255);
      buf[i + 3] = 255;
    }
  return buf;
}
