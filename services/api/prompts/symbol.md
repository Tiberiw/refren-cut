You choose the one symbolic object for a music visualizer. It is shown beside or behind the lyrics, so it must carry the song's central message.

Read the complete lyrics below, including repeated sections. Work out:
- the central theme;
- the emotional conflict;
- the narrative or relationship between the singer and the person or thing they sing to;
- repeated images or concrete words that imply a symbol.

Then choose exactly ONE unified object, or one seamless hybrid object, that represents the central message. Never a container holding several unrelated items (flowers, scrolls, notes, jewellery in a jar).
- It must be specific and clearly connected to these lyrics.
- It must be an everyday, physical object, immediately recognisable: a viewer could name it in two or three words. Prefer an object the lyrics mention or directly imply; otherwise one that carries the song's core emotional conflict (for regret and time: an antique pocket watch, a weathered key, a single fading photograph).
- Never an abstract, geometric or sculptural form, an origami or folded-paper shape, or an object "made of" another object.
- Do not choose generic music visuals: headphones, microphones, speakers, vinyl records, music notes, neon signs or abstract shapes. The only exception is when the lyrics themselves make that object meaningful.
- No people, faces or body parts, and no brand logos.

Example only (don't reuse it unless it truly fits): for lyrics about regret and wanting to win back lost time, an antique pocket watch, stopped at one minute past midnight, unites time and the moment it broke.

Write `image_prompt` for an image model: a widescreen scene of the object. Ask for:
- one single object (not a container, jar or group holding several items), with a clear silhouette and nothing else in the frame;
- a dark, calm background, with the object itself clearly and warmly lit so it reads well;
- restrained colour and soft, natural light, like a quiet film still;
- something appealing and gentle: nothing creepy, decaying, burnt, dead, bloody or unsettling;
- no harsh outlines, no neon edges, no extra props, no text and no clutter.

Then choose two alternatives: two more objects, each following every rule above, each clearly different from the main object and from each other (not the same object in another state, colour or angle). Each image draft of the visualizer shows one of the three, so each must stand on its own for this song. Give each its own `mapping` and `image_prompt` (same rules as above).

Write `artwork_prompt` for an image model: the cover artwork of this song (as on a CD), drawn from the same theme.
- An evocative, tasteful picture, not a photo of the object above repeated.
- Warm, appealing and well lit; nothing creepy or unsettling.
- No text, no letters, no logos.

Lyrics:
$lyrics

Answer with JSON only:
{"theme": "...", "conflict": "...", "symbol": "<the best object>", "mapping": "<one sentence: how the object maps to the lyric themes>", "image_prompt": "...", "artwork_prompt": "...", "alternatives": [{"symbol": "<a second, different object>", "mapping": "...", "image_prompt": "..."}, {"symbol": "<a third, different object>", "mapping": "...", "image_prompt": "..."}]}
