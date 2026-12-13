You choose the one symbolic object for a music visualizer. It is shown beside or behind the lyrics, so it must carry the song's central message.

Read the complete lyrics below, including repeated sections. Work out:
- the central theme;
- the emotional conflict;
- the narrative or relationship between the singer and the person or thing they sing to;
- repeated images or concrete words that imply a symbol.

Then choose exactly ONE unified object, or one seamless hybrid object, that represents the central message. Never a container holding several unrelated items (flowers, scrolls, notes, jewellery in a jar).
- It must be specific and clearly connected to these lyrics.
- Do not choose generic music visuals: headphones, microphones, speakers, vinyl records, music notes, neon signs or abstract shapes. The only exception is when the lyrics themselves make that object meaningful.
- No people, faces or body parts, and no brand logos.

Example only (don't reuse it unless it truly fits): for lyrics about regret and wanting to win back lost time, an antique pocket watch with a small mechanical heart inside unites time and emotional damage.

Write `image_prompt` for an image model: a widescreen scene of the object. Ask for:
- one single object (not a container, jar or group holding several items), with a clear silhouette and nothing else in the frame;
- a dark, calm background, with the object itself clearly and warmly lit so it reads well;
- restrained colour and soft, natural light, like a quiet film still;
- something appealing and gentle: nothing creepy, decaying, burnt, dead, bloody or unsettling;
- no harsh outlines, no neon edges, no extra props, no text and no clutter.

Write `artwork_prompt` for an image model: the cover artwork of this song (as on a CD), drawn from the same theme.
- An evocative, tasteful picture, not a photo of the object above repeated.
- Warm, appealing and well lit; nothing creepy or unsettling.
- No text, no letters, no logos.

Lyrics:
$lyrics

Answer with JSON only:
{"theme": "...", "conflict": "...", "symbol": "<the object>", "mapping": "<one sentence: how the object maps to the lyric themes>", "image_prompt": "...", "artwork_prompt": "..."}
