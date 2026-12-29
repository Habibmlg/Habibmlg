# Video

Contents: choosing a format, making a reel, spec format, editing their footage, filming help, sound without music, long video, checking.

## Choosing a format

Match it to how ready the creator is today (the ladder is in `coach.md`):

| Format | They need to do | Good for |
|---|---|---|
| Animated text | Nothing | The first weeks, tired days, a strong number |
| Text plus their voice | A voice recording on the phone, 30 seconds | Most weeks. The best value for effort |
| Screen recording plus voice | Record the screen while working | How I do it |
| Hands and objects plus voice | Film boxes, desk, writing | Build log |
| Talking to camera | Film themselves | Trust, once ready |

## Making a reel

```bash
python scripts/make_reel.py reel.json --out output/reel.mp4
```

You get a 1080x1920 MP4 and a cover image.

```json
{
  "lang": "en",
  "handle": "@handle",
  "tag": {"series": "Build log", "no": "001"},
  "week": 1,
  "voiceover": "voice.m4a",
  "scenes": [
    {"title": "300 books.\n*0 readers.*", "seconds": 2.5},
    {"layout": "list", "title": "What is missing", "items": ["Packaging", "A first customer"], "seconds": 4},
    {"type": "image", "src": "desk.jpg", "caption": "This is the *whole office*", "seconds": 2.5},
    {"type": "clip", "src": "take1-tight.mp4", "start": 0, "end": 6,
     "captions": [{"at": 0, "text": "So I asked"}, {"at": 1.4, "text": "ten *readers*"}]},
    {"layout": "cta", "title": "Come back *Sunday*", "seconds": 2.5}
  ]
}
```

A complete text only one to copy from: `assets/examples/first-reel.json`.

- **text scenes** (the default type) take the same layouts as graphics. Lines appear one after another.
- **image scenes** get a slow zoom.
- **clip scenes** are cropped to fill a vertical frame. `"mute": true` drops the sound.
- **voiceover:** text and photo scenes stretch or shrink to match its length. Clip sound drops low under it. Use `"fit_to_voice": false` to keep your own timing.
- For Urdu or Hindi, set `lang` for the whole reel or a single scene.

**Timing:** people need about a third of a second per word, plus a little. Under 2 seconds nothing is read. Over 4 seconds without a change, thumbs move. A text only reel works best at 8 to 20 seconds.

**The first frame** is a hook, a cover and a decision, all in one. It must make sense with no sound.

## Editing their footage

1. **Look first.** Pull a few frames and check for anything private, or anything that crosses a line in the profile, before doing any work.
   ```bash
   ffmpeg -i take.mp4 -vf "fps=1/2,scale=300:-1,tile=5x3" -frames:v 1 look.png
   ```
2. **Cut the pauses.**
   ```bash
   python scripts/tighten_clip.py take.mp4 --out take-tight.mp4
   ```
   Too choppy? `--pause 0.7`. Noisy room and nothing cut? `--level -26`. Soft voice getting cut? `--level -38`.
3. **Start at the best line.** Usually it is 5 to 10 seconds in. Cut the greeting.
4. **Captions.** If speech to text is available, use it, then correct names and Hindi/Urdu words by hand. If not, ask for the script or the words they said. Never guess what someone said. Time the captions in chunks of 2 to 5 words, after tightening, since cutting changes every time code.
5. **Something new** every 3 or 4 seconds: a photo, a text scene, a closer crop.

The original file is never overwritten.

Real limits: this makes clean, simple edits. It does not do motion tracking, colour grading, or green screen. For those, Canva or CapCut is better, so say so and give a cut list with times.

## Filming help for a shy person

Give only the parts that apply today. A long list scares people off.

- Phone on a stack of books at eye level. Face the window, do not sit with it behind you.
- Phone close, about an arm's length. Nearness fixes sound more than any microphone.
- Look at the lens, not at yourself. A small sticker beside the lens helps.
- One sentence at a time. Pause. Next sentence. The pauses get cut out, so nobody ever sees them.
- Talk to one real person you like, by name in your head.
- Do three takes and stop. The third is nearly always fine, and the tenth never is.
- Record everything for the week in one sitting, with a change of clothes.

## Sound without music

For creators who do not use music, silence has to look like a choice:

- **Voice is the soundtrack.** It is also what makes people feel they know someone.
- **Natural sound:** a door opening, tape on a box, typing, a pen, a street. Film 10 seconds of each and build a small library. It becomes a signature.
- **Text only:** let the words move at speaking speed.

Two notes for posting: do not pick a track when the app suggests one, and check that no radio, TV or shop music is playing behind the voice.

This helps in one more way. No music means no copyright claims, and on YouTube a Short over a minute with a music claim gets blocked.

## Long YouTube video

Give them: a chapter by chapter script, a shot list, the title with two spares, the thumbnail file, a description with chapters, and three short clips to cut from it. The first one worth making is "I built [this]. Here is every step." because the raw material already exists.

## AI and honesty

YouTube asks creators to declare realistic content that was made or changed with AI. Animated text, captions and cutting do not need it. A cloned voice or a realistic fake scene does. Better still, do not make those at all, since this brand runs on being real.

## Check before sending

Pull frames and look:

```bash
ffmpeg -i reel.mp4 -vf "fps=2,scale=220:-1,tile=8x4" -frames:v 1 check.png
```

1. Does frame one work with no sound?
2. Is all text clear of the bottom fifth and the right edge?
3. Are captions correct and on time?
4. Is anything private in the frame?
5. Does the ending say what is next?
