// A 30 s project on a 124 BPM grid for building the editor without the API: /jobs/x/edit/c1?fake=1.
import type { Project } from "@composition/types";

export function fakeProject(): Project {
  const beat = 60 / 124;
  const length = 30;
  const beats = Array.from({ length: Math.floor(length / beat) + 1 }, (_, i) => +(i * beat).toFixed(4));
  const cutEvery = 4; // one bar
  const shots = [];
  for (let b = 0, i = 0; b * beat < length; b += cutEvery, i++) {
    const start = b * beat;
    const len = Math.min(cutEvery * beat, length - start);
    shots.push({
      id: `s${i + 1}`, shot_ref: `concert-${(i * 7) % 23 + 1}`, clip_t: +start.toFixed(4), length: +len.toFixed(4),
      footage: i % 3 ? "proxies/concert.mp4" : "proxies/studio.mp4", footage_start: 10 + i * 4.3,
      footage_duration: 182, speed: 1, frame_blend: false, crop_x: 0.5, crop_y: 0.5, punch: i % 2 ? 0.12 : 0,
      transition_in: (i === 0 ? "none" : ["none", "flash", "whip", "zoom"][i % 4]) as Project["shots"][0]["transition_in"],
    });
  }
  const lyrics = ["ȚINE-MĂ APROAPE", "NU-MI DA DRUMUL", "ÎN NOAPTEA ASTA", "DANSĂM PE MARGINE", "ȚINE-MĂ APROAPE",
                  "PÂNĂ LA ZIUĂ"];
  const captions = lyrics.map((line, li) => {
    const words = line.split(" ");
    const t0 = 0.3 + li * 4.6;
    return { id: `l${li + 1}`, y: 0.72,
             words: words.map((w, wi) => ({ w, start: +(t0 + wi * 0.7).toFixed(2), end: +(t0 + wi * 0.7 + 0.55).toFixed(2) })) };
  });
  const effects = beats.filter((_, i) => i % 4 === 2).slice(0, 14).map((t, i) => ({
    id: `e${i + 1}`, t, type: (i % 2 ? "punch_in" : "flash") as "punch_in" | "flash", duration: i % 2 ? 0.3 : 0.1,
    intensity: 0.6,
  }));
  return {
    version: 0, job_id: "fake", clip_id: "c1", song_start: 47.4, length, fps: 30, width: 1080, height: 1920,
    part: "chorus", style: "normal", pack: "punch", look: "punchy", seed: 1,
    caption_style: { font: "Poppins ExtraBold", highlight: "#FFE500", text: "#FFFFFF", outline: "#000000" },
    adjustment: { exposure: 0, contrast: 0.15, saturation: 0.1, temperature: 0.05, vignette: 0.2, grain: 0.1 },
    shots, effects,
    effects_enabled: { punch_in: true, flash: true, whip: true, shake: true, build_zoom: true },
    captions,
    audio: { src: "song.wav", fade_in: 0, fade_out: 0.8 },
    markers: { beats, downbeats: beats.filter((_, i) => i % 4 === 0), kicks: beats.filter((_, i) => i % 2 === 0),
               snares: beats.filter((_, i) => i % 2 === 1), vocal_peaks: [4.2, 13.5],
               sections: [{ start: 0, end: 23.2, label: "chorus" }, { start: 23.2, end: 30, label: "verse" }] },
    meta: { reason: "Opens right on the first chorus line.", tiktok_caption: "„Ține-mă aproape” #muzica",
            score: 7.4, ai_pick: false, variant_of: null, edited_by: "ai" },
  };
}
