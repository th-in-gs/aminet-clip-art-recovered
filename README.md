# Aminet clip art, recovered

In the 1980s and 1990s, if you wanted a picture in your newsletter, party invitation or Christmas card, you used clip art. This is a collection of 883 pieces of it, rescued from [Aminet](https://aminet.net/), the Amiga file archive, and made usable again: page borders, blank signs, animals, holidays and a great deal of Christmas.

<img src="docs/examples/showcase.png" width="860" alt="A dozen pieces from the collection, including a wreath of flowers, an owl, a teddy bear with a blank sign, a haunted house, Santa and a penguin on skis">

Most of it was locked in Amiga picture files that few programs open today. Here every picture is a PNG, and all but one are also vector art (SVG) that stays sharp at any size.

**[Browse the collection](https://th-in-gs.github.io/aminet-clip-art-recovered/)**, with contact sheets and a zoomable view of every picture.

**[Download everything](https://github.com/th-in-gs/aminet-clip-art-recovered/archive/refs/heads/main.zip)** as a zip file. To browse your own copy, run `python3 tools/serve.py` and visit <http://localhost:8017/>. (Opening `index.html` straight from disk works in some browsers, but Safari may block the images and styling.)

## What was done

This work was done with AI, with a lot of human feedback and direction. The AI, Anthropic's Claude, wrote the code and made the repairs. [Jamie Montgomerie](https://www.blog.montgomerie.net/) decided what to aim for, looked through the results, and sent back whatever looked wrong. The artwork itself is not AI-generated: it was all drawn decades ago, and the aim was to recover it, not reinvent it.

- **Traced to vector.** All 744 bitmaps now have an SVG version. The dotted shading many of them use is kept as dots, not smeared into blobs. [More](#conversion)
- **Given transparent backgrounds.** The Amiga files had none, so nearly everything sat on a white page. [More](#transparent-pages)
- **Cropped and cut out.** Wide blank margins are gone from 298 pictures, and 27 crowded sheets have been cut into 346 separate pictures. [More](#cropping-and-pieces)
- **Smoothed.** 79 pictures had been widened at some point by repeating columns of pixels, which left stepped edges. They have been redrawn from their true pixels. [More](#repeated-pixels)
- **Put back in shape.** 53 pictures had been squashed or stretched. [More](#proportions)
- **Repaired.** 52 files had some damage, mostly a stray line along one edge. [More](#damaged-files)

| As stored on Aminet | Proportions corrected |
|---|---|
| <img src="original-size/Xmas3/snowman6.png" width="200" alt="Snowman in an arch, squashed"> | <img src="docs/examples/snowman6.png" width="200" alt="Snowman in an arch, correct proportions"> |

The [before and after](sheets/repairs.xhtml) page shows every picture that was reshaped, smoothed or repaired. The untouched bitmaps are kept too.

## What is here

The 744 bitmaps each come in three forms, with the same name in each folder:

| Folder | Contents |
|---|---|
| [`original-size/`](original-size) | The bitmap at its original pixel size, with its background and any damage repaired (PNG). This is the size stored in the Amiga file, except for 79 pictures that had been enlarged earlier by [repeating pixels](#repeated-pixels); there it is the size before that |
| [`corrected-size/`](corrected-size) | The same picture in its true proportions, on a transparent background (PNG). For 239 of the 744 only the [background](#transparent-pages) changed. Wide blank margins are [cropped](#cropping-and-pieces) from 298 of them |
| [`vector/`](vector) | The corrected picture traced as vector art (SVG) |

The 139 EPS pictures were vector art from the start, so they have no original bitmap. They are in `vector/eps-borders` and `vector/eps-holiday`, with PNG versions in [`preview/`](preview). Both have [transparent backgrounds](#transparent-pages). One of them, `eps-holiday/tree`, is a photograph and has only a PNG, with its background.

Also here:

- [`pieces/`](pieces): 346 separate pictures cut from 27 crowded sheets, each as PNG and SVG ([browse them](sheets/pieces.xhtml))
- [`as-found/`](as-found): the untouched bitmaps of the 131 files that needed repair or had repeated pixels
- [`data/images.csv`](data/images.csv), [`data/eps.csv`](data/eps.csv) and [`data/pieces.csv`](data/pieces.csv): every picture, with sizes, what was changed and why
- [`docs/readmes/`](docs/readmes): the original Aminet readmes
- [`tools/`](tools): the code that made all this

In `corrected-size/`, `vector/`, `pieces/` and `preview/`, black-and-white pictures are black on transparent, with no white at all, so put them on something light. Colour pictures have a transparent page, while [white inside the drawing stays solid](#transparent-pages). In `original-size/` every picture still has its background. The SVGs of the 256-colour Christmas clips and a few heavily dotted pictures are large, up to 4.5 MB; the PNGs are often the better choice for those.

## Where it came from

Aminet grew out of an Amiga FTP archive started by Swiss computer science students, and has been [run under that name since the early 1990s](https://wiki.aminet.net/The_history_of_Aminet). It reached people without internet access through bulletin boards and CD-ROMs. It is still online, which is why any of this survives.

Most of these pictures are older than their time on the Amiga. They were drawn or scanned for early desktop publishing on the Macintosh and the PC, passed from collection to collection, and arrived on Aminet in the mid-1990s with the artists' names long gone.

The nine largest sets came with no author, no uploader and no explanation: just a title and a neat catalogue.

> ```
> Short:        Page borders
> Architecture: generic
>
> Picture               Category     Description            Size
> -------               --------     -----------            ----
> alphabet.iff          Borders1                            891x1318x 1
> angel.iff             Borders1                           1008x 671x 1
> ```
> [Borders1.readme](docs/readmes/clip_Borders1.readme)

Whoever compiled it was careful. All 699 sizes in those catalogues match the files exactly, and their few descriptions ("cake", "witch", "right bent") are used as captions on the contact sheets.

The two EPS sets are as brief:

> Various EPS (Encapsulated PostScript) files of a holiday theme.
>
> [holiday.readme](docs/readmes/eps_holiday.readme), which gives the author as "Unknown"

Only the 256-colour Christmas clips have a name attached. They were uploaded by Stéphane Dudez:

> A lot of beautiful cliparts in 256 colors,IFF format,for christmas.
> If you like it,I can make others themes for you ...
> Just send me a little mail !
>
> [ChristmasClip1.readme](docs/readmes/clip_ChristmasClip1.readme)

### The archives

| Aminet package | Subject | Pictures | Readme |
|---|---|---|---|
| [pix/clip/Borders1](https://aminet.net/package/pix/clip/Borders1) | Page borders | 83 | [copy](docs/readmes/clip_Borders1.readme) · [Aminet](https://aminet.net/pix/clip/Borders1.readme) |
| [pix/clip/Borders2](https://aminet.net/package/pix/clip/Borders2) | Page borders | 83 | [copy](docs/readmes/clip_Borders2.readme) · [Aminet](https://aminet.net/pix/clip/Borders2.readme) |
| [pix/clip/Borders3](https://aminet.net/package/pix/clip/Borders3) | Page borders | 83 | [copy](docs/readmes/clip_Borders3.readme) · [Aminet](https://aminet.net/pix/clip/Borders3.readme) |
| [pix/clip/Borders4](https://aminet.net/package/pix/clip/Borders4) | Page borders | 79 | [copy](docs/readmes/clip_Borders4.readme) · [Aminet](https://aminet.net/pix/clip/Borders4.readme) |
| [pix/clip/Holiday1](https://aminet.net/package/pix/clip/Holiday1) | Holidays | 88 | [copy](docs/readmes/clip_Holiday1.readme) · [Aminet](https://aminet.net/pix/clip/Holiday1.readme) |
| [pix/clip/Holiday2](https://aminet.net/package/pix/clip/Holiday2) | Holidays | 86 | [copy](docs/readmes/clip_Holiday2.readme) · [Aminet](https://aminet.net/pix/clip/Holiday2.readme) |
| [pix/clip/Xmas1](https://aminet.net/package/pix/clip/Xmas1) | Christmas | 66 | [copy](docs/readmes/clip_Xmas1.readme) · [Aminet](https://aminet.net/pix/clip/Xmas1.readme) |
| [pix/clip/Xmas2](https://aminet.net/package/pix/clip/Xmas2) | Christmas | 66 | [copy](docs/readmes/clip_Xmas2.readme) · [Aminet](https://aminet.net/pix/clip/Xmas2.readme) |
| [pix/clip/Xmas3](https://aminet.net/package/pix/clip/Xmas3) | Christmas | 65 | [copy](docs/readmes/clip_Xmas3.readme) · [Aminet](https://aminet.net/pix/clip/Xmas3.readme) |
| [pix/clip/ChristmasClip1](https://aminet.net/package/pix/clip/ChristmasClip1) | Christmas, 256 colours | 20 | [copy](docs/readmes/clip_ChristmasClip1.readme) · [Aminet](https://aminet.net/pix/clip/ChristmasClip1.readme) |
| [pix/clip/ChristmasClip2](https://aminet.net/package/pix/clip/ChristmasClip2) | Christmas, 256 colours | 25 | [copy](docs/readmes/clip_ChristmasClip2.readme) · [Aminet](https://aminet.net/pix/clip/ChristmasClip2.readme) |
| [pix/eps/borders](https://aminet.net/package/pix/eps/borders) | Borders, EPS | 53 | [copy](docs/readmes/eps_borders.readme) · [Aminet](https://aminet.net/pix/eps/borders.readme) |
| [pix/eps/holiday](https://aminet.net/package/pix/eps/holiday) | Holidays, EPS | 86 of 94 | [copy](docs/readmes/eps_holiday.readme) · [Aminet](https://aminet.net/pix/eps/holiday.readme) |

## Rights

The artwork is not mine, and I can't grant you a licence to it. These packages have been freely downloadable from Aminet for about thirty years, but their readmes state no licence, and for nearly all of the pictures the artist is unknown. Please keep that in mind before using them commercially.

The scripts in `tools/`, and the web pages they generate, are released into the public domain under the [Unlicense](tools/LICENSE). That covers the code only, not the pictures.

Eight EPS pictures from `pix/eps/holiday` are deliberately left out:

| File | Why |
|---|---|
| `autmnshd`, `hrvstcrv`, `dwminorh` | Samples from a design studio, with its advertising in the picture |
| `dwtnksgv` | From the same studio, marked "THIS IS NOT Public Domain!" |
| `santsdnr`, `twohands`, `brdfprds` | Carry a named copyright notice |
| `masks` | A real event's flyer, with a telephone number |

If you made any of this art, I'd love to credit you, or remove it if you prefer. Please open an issue.

## Technical details

This section separates what the files state from what I infer from them.

### Where the nine large sets came from

**In the files:**

- All 699 pictures carry the same note: `Written by ASDG's Art Department Professional IFF3.0.4`, dated 22 or 23 June 1995. ASDG's [Art Department](https://www.atarimagazines.com/compute/issue124/P205_1_REVIEWS_THE_ART_DEPARTMENT.php) was a well-known Amiga image processor. Those dates match the archives' own timestamps, so they record when each file was saved.
- 230 of them have a later archive timestamp, 8 July 1995, but no newer note. Something other than Art Department touched them last.
- Some pictures still have an older filename drawn into the image. `Holiday1/children` says `ART114.PCX`; `easter12`, `halloween03`, `halloween04` and `Holiday2/valentines0` have similar labels (`ART042`, `ART082`, `ART109`, `ART077`). PCX was the format of PC Paintbrush on MS-DOS. `Borders3/misc3` says `BORDER1.MAC`, a common name for a MacPaint file.
- 33 pictures are exactly 576×720 pixels, the [fixed page size of MacPaint](https://www.fileformat.info/format/macpaint/egff.htm).
- The "DPI" stored in many files is not a print resolution. 254 say 640×350, 18 say 640×200 and 12 say 640×480: the EGA, CGA and VGA screen modes of a PC. Another 78 simply repeat the picture's own size.

**Inferred:** much of this art took the route **MacPaint or a scanner → PCX on a PC → Art Department Professional on an Amiga → IFF on Aminet**. PCX headers have resolution fields that [paint programs often filled with the screen mode](https://gist.github.com/warmwaffles/64d1a8c677997fc8c3df4fa7364d33cc) rather than a real DPI, which would explain those odd values. Not every file need have taken every step.

**An open puzzle:** Aminet lists these packages under 2 April 1995, yet the files inside were saved in June and July. The listed date cannot be when these exact archives were uploaded. I don't know why.

### The 256-colour Christmas clips

These were saved by different software. They have no Art Department note, but they do contain an `XBMI` block, [defined by Soft-Logik](https://wiki.multimedia.cx/index.php/IFF), publisher of the Amiga desktop publishing program PageStream. That suggests they passed through a Soft-Logik product or something compatible. Their archive dates are from December 1996.

### The EPS files

These came from the Macintosh, and unlike the bitmaps they say so. Nearly all name Adobe Illustrator (1.0 beta to 3.0) or FreeHand as their creator, and their creation dates run from 1987 to 1991, with more than half from 1989. The 8-letter names (`chrstmsr`, `hldygrtn`) are typical of files squeezed onto MS-DOS, so they probably also passed through a PC. Their archive dates are 28 March 1996.

Each file also has a "For" field with the registered user of the software. These include design studios and at least one newspaper. They are not proof of authorship: 14 of the border files claim to belong to "Steve Jobs (NeXT)".

### Conversion

- **Bitmaps:** decoded with a small ILBM reader, resized with a Lanczos filter where the proportions changed, and saved as 1-bit or colour PNG.
- **Tracing:** [potrace](https://potrace.sourceforge.net/), from the true pixels where columns had been repeated. Colour pictures are traced as one stacked layer per colour. For the scanned Christmas clips the layers run from light to dark, which keeps stray colours from showing along the edges. `Borders2/border58` to `border61` are made of single-pixel checkerboards that tracing would destroy, so their SVGs reproduce each pixel exactly.
- **Dotted shading:** an outline tracer has nothing to follow in a patch of single dots, so it drops them or fuses them into worms. Black-and-white pictures with dotted shading are taken apart first ([`tools/dots.py`](tools/dots.py)): isolated dots become small circles, densely dotted areas are traced without joining neighbours, and only the rest is traced as ordinary outlines. Pictures shaded like photographs, such as Liberty's face, have irregular dots that would still come out as swirls, so in 23 of them, chosen by eye, any busy area is treated as dotted too. The same rule spoils fine line art, so it isn't used elsewhere. In 16 colour pictures, each dotted area gets its commonest colour as a flat shape, with the other colours put back on top as dots. The result looks rather like a newspaper's stippled portraits. Turning the dots back into greys was tried and rejected, because it looked blurry and wrong. The `svg` column in the data files says how each picture was traced.
- **EPS:** converted with pstoedit, then framed using the bounding box in each file.
- **Checks:** every traced SVG was rendered and compared with its PNG, and every EPS conversion with Ghostscript's rendering of the original. EPS colours are plain RGB conversions, so they look brighter than a simulation of printing inks would.

### Transparent pages

The Amiga files have no transparency: a header field for it exists, but none of these files uses it. In the black-and-white pictures all white has been made transparent. Clearing only the page would have been unreliable there, because many outlines have breaks in them.

In 73 colour pictures the page around the drawing has been made transparent ([`tools/clear.py`](tools/clear.py)). White joined to the edge of the page is cleared, and white enclosed by the drawing, such as snow, faces and blank panels, stays solid. Two things were set by eye: which enclosed patches are really gaps, such as ribbon loops and the space between a sledge's runners, and where a broken outline had to be closed to keep the page from leaking in.

The EPS pictures never had a page, but 75 of the black-and-white ones had white shapes laid over black ones to make the gaps. Those have been cut out of the black ([`tools/cutout.py`](tools/cutout.py)), so they are black on transparent too. In the EPS pictures with greys or colours, white that was drawn stays solid.

Seven pictures had a coloured page instead of a white one: four bursts, `Borders3/jet`, `Borders3/liner` and `Borders4/plane0`. `original-size/` still has every page as it was.

In the scanned Christmas clips, outlines fade into the white paper over a few pixels, which would leave a pale halo. Each of those pixels is given the colour of the nearby outline, and is made as transparent as it was white.

### Cropping and pieces

Many pictures sit in a corner of a mostly empty page. Where trimming the blank margins saves at least 10% of the area, `corrected-size/` and `vector/` are cropped to the drawing plus a narrow border. Nothing is scaled, and `original-size/` keeps the full page. Ten files also lost a single stray dot that sat alone, far from the drawing.

Some files are sheets of unrelated pictures. `Borders3/misc6` holds 86, `Borders3/misc2` has 34 inside a large scrolled frame, and `Borders2/fairy_tale` is one complete border inside another. `pieces/` has each picture on its own, numbered roughly in reading order. The splitting groups marks that are close together, corrected by hand in [`tools/pieces.py`](tools/pieces.py) where that joined or divided the wrong things. Seventeen files had a catalogue label, a file name such as "ART042.PCX" or a page number beside the artwork. Those are removed from `corrected-size/` and `vector/`, but `original-size/` still has them ([`tools/labels.py`](tools/labels.py) lists them all). Three sheets are in the archives twice, and are split only once.

The tiniest geometric pieces, and a few with very thin lines, have SVGs that reproduce every pixel, because smoothing would spoil the design. `data/pieces.csv` says which.

### Repeated pixels

Some pictures looked blocky even at full size. In 77 of them, such as `Borders2/circle_flowers`, every column is an exact copy of its neighbour, while the rows are all different. The true picture is half as wide, with pixels twice as wide as they are tall. Someone doubled the columns to give it the right shape on a square-pixel screen. That is a sensible fix, but it leaves two-pixel steps on every edge, and tracing the enlarged picture faithfully traces the steps:

<img src="docs/repeated-pixels.png" width="610" alt="Close-up of curls of hair: stepped edges on the left, smooth on the right">

For these pictures:

- `original-size/` has the true pixels, so they look squeezed to half their width
- `vector/` is traced from the true pixels, and the outlines are then stretched to the right shape
- `corrected-size/` is drawn from that outline. It keeps every row at 1:1 and fills in the width smoothly

The doubling can be checked exactly: repeating the true columns gives back the stored picture, apart from a few retouched pixels in some files. The doubled pictures all come from the sets saved in June 1995, but nothing records who doubled them, or where.

Two more, `Borders1/boom0` and its copy `Borders2/explosion1`, are `boom1` widened 1.5 times by repeating every other column. Other pictures that look rough are simply small or coarsely scanned; no larger or cleaner version is hidden inside them.

### Proportions

IFF files store a pixel shape, because Amiga pixels were often not square. In 696 of the 744 files that shape is just the "DPI" above turned into a ratio, so it usually describes a screen that has nothing to do with the picture. Applying it would have distorted hundreds of good pictures: circles such as `Borders2/clockface` are already round without it. The default here is therefore to ignore it.

53 pictures really were distorted. Most belong to a group of 82 small Christmas clips marked 320×350. 65% of those have nearly the same box shape (width 0.78 to 0.92 of height), against 20% of the other Christmas art, whatever they show. The likely cause is that someone fitted each one to a standard box, making round things narrow and tall things wide. That would also explain why each needs a different correction.

Nothing records the true proportions, so they were worked out from the pictures:

| Evidence | Files |
|---|---|
| Rings, arches or a moon that should be round, or a better copy of the same drawing | 13 |
| Thickness of pen lines: stretching a drawing sideways thickens its upright strokes but not its level ones | 26 |
| Roundness of berries and beads | 2 |
| The file's own pixel shape, where the picture supports it | 6 |
| By eye | 6 |

The line-thickness method was tested on 14 clips of known shape: its typical error was 5%, its worst 12%. It is not reliable alone, so those results were also checked by eye, and most of its suggestions for the Borders and Holiday sets were rejected. A few pictures may still be slightly off. If one looks wrong to you, please open an issue.

`Borders1/border18` and `Borders2/circle0` are the same drawing at two widths, as are `Borders1/boom0` and `boom1`. They look like deliberate variants, so each keeps its own width.

### Damaged files

Only 52 of the 744 files were damaged, nearly all of them slightly.

| Damage | Files | Repair |
|---|---|---|
| Solid line along the right or bottom edge | 38 | Removed |
| Black and white swapped | 10 | Swapped back. In `Borders2/flower00` only a rectangle in the middle of the page was swapped. `Xmas1/decopair` was also cropped to its drawing |
| Magenta on blue | 3 | Black on white; the drawing was intact |
| Scrambled data | 1 | See below |

| As found | Repaired |
|---|---|
| <img src="as-found/Holiday1/elf0.png" height="200" alt="Magenta elf on blue"> | <img src="docs/examples/elf0.png" height="200" alt="Black elf on white"> |
| <img src="as-found/Xmas1/decor.png" height="200" alt="Garbled stripes with a barely visible figure"> | <img src="docs/examples/decor.png" height="200" alt="A bird in a Santa hat, a man hanging lights, and a bird on a branch"> |

**`Xmas1/decor`** looked like a barcode. Wherever a row contained a run of identical bytes, every second byte had been replaced by the last byte before the run, and the run had been stored one byte short, sliding the rest of the row 8 pixels left. That pattern suggests a faulty run-length decoder somewhere along the way. Because the damage was regular, it could be undone: of all the ways to read each row as damaged runs and ordinary bytes, the repair picks the simplest one that also fits the row above. Every pixel comes from the file itself. A clean copy of the man on the ladder in `Xmas2/lights` was used only to check the result and set the proportions.

Two pictures are incomplete in the originals and can't be fixed: `Holiday2/newyear8` (a headless body and part of a hat) and probably `Holiday2/newsyear`.

### Rebuilding

To rebuild everything from the Aminet archives:

```sh
brew install potrace pstoedit ghostscript librsvg sevenzip
python3 -m venv .venv && .venv/bin/pip install pillow numpy skia-pathops
PY=.venv/bin/python tools/run_all.sh
```

This downloads the 13 archives, checks them against [`data/archives.sha256`](data/archives.sha256), and rebuilds every image, table and contact sheet.

## Credits

The analysis, repairs, code and website were done with Claude, Anthropic's AI model, in Claude Code, with feedback and direction throughout from [Jamie Montgomerie](https://www.blog.montgomerie.net/), who has a good eye for a squashed snowman.
