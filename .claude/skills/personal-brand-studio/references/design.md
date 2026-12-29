# Design

Contents: the look, making files, spec format, layouts, sizes, thumbnails, photos, Canva, checking.

## The look: a painted shop front

The brand looks like a shop being painted before it opens. Flat strong colour, thick lettering, and a shop awning along the top of covers.

**The awning is the signature.** It has 12 stripes. Set `"week": N` and that many are painted in, the rest are dashed outlines. Someone who sees three posts notices the shop getting closer to opening. Leave `week` out for a full awning, for posts that are not part of the build log.

**The tag** is a small shelf label with the series name and number: `Build log | 004`. It tells a new viewer there are more to see.

| Name | Hex | Job |
|---|---|---|
| Cobalt | `#2142D8` | Main colour, covers |
| Mango | `#FFC52E` | Marker highlight, last slide |
| Ink | `#15172E` | Text, serious posts |
| Chalk | `#F4F6FB` | Calm inner slides |
| Awning red | `#E4452B` | Awning only. Used anywhere else, it stops being special |

**Type:** Anek (Latin and Devanagari, one family), and Nastaliq for Urdu. If the Jameel Noori Nastaleeq font is installed, the renderer finds and uses it. Otherwise it uses the bundled Noto Nastaliq Urdu.

**Highlight one thing.** Put `*stars*` around the one or two words that matter and they get a painted marker. Highlighting two things on a slide means highlighting nothing.

If the creator wants a different look, change the colours in `THEMES` in `scripts/render_design.py` and update this table. Changing the look every few weeks costs recognition, so say that before doing it.

## Making files

Write a JSON file, then:

```bash
python scripts/render_design.py post.json --out output            # PNGs
python scripts/render_design.py post.json --out output --pdf      # plus a PDF for LinkedIn
python scripts/render_design.py post.json --out output --sheet    # plus one overview image
```

Text sizes itself to fit. If a line ends with `<--`, there is too much text. Fix it by cutting words. Then look at the overview, and at the cover in full size.

```json
{
  "name": "build-log-001",
  "format": "ig-portrait",
  "lang": "en",
  "handle": "@handle",
  "tag": {"series": "Build log", "no": "001"},
  "week": 1,
  "slides": [
    {"layout": "cover", "title": "My shop has 300 books and *0 readers*.", "sub": "Here is what is missing."},
    {"layout": "point", "n": "1", "title": "No packaging", "text": "I listed the books before working out how to post them."},
    {"layout": "cta", "title": "Follow until the *doors* open.", "text": "Opening a shop too? Tell me what you sell."}
  ]
}
```

A complete one to copy from: `assets/examples/first-carousel.json`.

`lang` is `en`, `hi` or `ur`. Use `en` for Hinglish and Roman Urdu. Any slide can override `lang`, `theme`, `format` or `tag`. Use `"tag": null` to hide the tag. `\n` forces a line break.

## Layouts

| Layout | Fields | Use for |
|---|---|---|
| `cover` | title, sub | First slide, single posts, thumbnails, pins |
| `point` | n, title, text | One idea |
| `list` | title, items, text, numbered | 3 to 5 short items |
| `number` | title, number, text | One real number, very big |
| `compare` | title, left, right (each with title and items) | Thought and true, before and after |
| `quote` | title, sub | Their own words, or a customer's with permission |
| `cta` | title, text | Last slide, one ask |

Themes: `cobalt`, `mango`, `chalk`, `ink`. If none is given, slides rotate through a good order.

Add a photo with `"image": "photo.jpg"`. On thumbnails, `"image_side": true` puts it on the right with the words on the left. `"image_focus": "top"` controls the crop. `"awning": false` removes the awning.

## Sizes

| `format` | Pixels | For |
|---|---|---|
| `ig-portrait` | 1080x1350 | Instagram and Facebook feed, the default |
| `ig-tall` | 1080x1440 | Instagram feed, matches the 3:4 profile grid |
| `square` | 1080x1080 | Anywhere, when unsure |
| `vertical` | 1080x1920 | Stories, reel covers. Text already avoids the app buttons |
| `yt-thumb` | 1280x720 | YouTube thumbnail |
| `pin` | 1000x1500 | Pinterest |
| `li-carousel` | 1080x1350 | LinkedIn, with `--pdf` |
| `link` | 1200x630 | Link preview |
| `yt-banner` | 2560x1440 | Channel banner. Text stays in the middle that phones show |
| `li-banner` | 1584x396 | LinkedIn profile banner. Left side kept clear for the photo |
| `fb-cover` | 1640x624 | Facebook page cover |

## Thumbnails

A thumbnail is seen at the size of a postage stamp. 2 to 5 words, one picture, one feeling. Shrink it to 160 pixels wide and look: if it cannot be read, use fewer words. Do not put anything important in the bottom right corner, where YouTube prints the video length.

A real photo beats any graphic. For a shy person that can be hands, the laptop, boxes, or the back of their head at the desk. A face can come later.

## Photos

- Use the creator's own photos first, even average ones. Real is the brand.
- Look at each photo before using it: nobody who did not agree to be in it, no address, number plate, phone number or private document in the frame.
- Do not generate images that pretend to be real: fake shelves, fake customers, fake order screens. A drawing or diagram that is clearly a drawing is fine.
- Do not change how a real person looks. Light, crop, colour and background clean up are fine.

## Canva

When they want to edit something themselves:
1. Set up a Brand Kit with the five colours above. If Anek is not in the font list, use Mukta or Poppins. Uploading a font needs a paid plan.
2. Give them the finished PNG and the text, so they can rebuild it or place new things on top.
3. For a post they will repeat, describe a template: what is fixed, what changes each week.

Making it here is quicker for text posts. Canva is better for photo collages and quick changes on the phone.

## Check before sending

1. Look at the picture. Really look.
2. Can the cover be understood in one second by someone who has never heard of them?
3. Is any text cut off or too small?
4. One highlight?
5. Right handle, number and week?
6. Hindi or Urdu: are the letters joined properly and is the spelling right?
