# FreeConvert — Public Feature Inventory

**Research date:** 2026-11-24/25 · **Method:** built-in browser (rendered DOM, `get_page_text`, in-page `fetch()` of server-rendered HTML from the same origin, Resource Timing entries). No login, no paid features, no bypassing of any control.

Evidence labels: **CONFIRMED** (directly observed) · **INFERRED** (strongly supported) · **POSSIBLE** (plausible) · **UNKNOWN**.

> Scope honesty: the *navigation inventory* below is complete for the site's main menu as rendered on 2026-11-24 (extracted programmatically from every `<a href>` in the page). *Per-tool settings* were inspected for only a few tools (PNG→JPG, Compress PDF). Everything else is labelled accordingly. Marketing numbers ("1500+ conversions") are recorded as **claims**, not verified facts.

## 1. Global facts

| Fact | Label | Evidence |
|---|---|---|
| Free max file size "1GB", "Sign Up for more" | CONFIRMED | Upload box text on every converter page |
| Upload sources: Device, Dropbox, Google Drive, OneDrive, URL | CONFIRMED | "Choose Files" dropdown text |
| File input allows multiple files; no client-side `accept` filter | CONFIRMED | `input#file` → `multiple=true`, `accept=""` |
| Drag-and-drop ("Drop any files here!") | CONFIRMED | Upload box text |
| Files auto-deleted after 8 hours (website) | CONFIRMED (as stated policy) | Page copy + post-conversion banner |
| Imported API files stored up to 4 hours | CONFIRMED (as stated policy) | API docs → Terminology |
| "1500+ file conversions", "500+ image formats", "60+ video formats", "50+ archive conversions", "200+ formats via API" | CONFIRMED as *marketing claims*; counts UNKNOWN | Page copy |
| Terms consent line under upload box | CONFIRMED | "By proceeding, you confirm you own the rights…" |
| Free usage metered in "conversion minutes" (20/day, 5 per file) | CONFIRMED (as stated policy) | Pricing FAQ |
| Ads shown to free users; paid plans "No Ads" | CONFIRMED | GPT/Prebid/APS scripts loaded; pricing copy |
| UI available in 16 languages | CONFIRMED | Footer language list |
| Release label "v2.30" with `/changelog` | CONFIRMED | Footer |

## 2. Navigation inventory (main menu, CONFIRMED)

### Convert
| Group | Tools (URL slug) |
|---|---|
| Video & Audio | Video Converter `/video-converter`, Audio Converter `/audio-converter`, MP3 Converter `/mp3-converter`, MP4→MP3 `/mp4-to-mp3`, Video→MP3 `/convert/video-to-mp3`, MP4 Converter `/mp4-converter`, MOV→MP4 `/mov-to-mp4`, MP3→OGG `/mp3-to-ogg` |
| Image | Image Converter `/image-converter`, WEBP→PNG, JFIF→PNG, PNG→SVG, HEIC→JPG, HEIC→PNG, WEBP→JPG, SVG Converter |
| PDF & Documents | PDF Converter, Document Converter, Ebook Converter, PDF→Word, PDF→JPG, PDF→EPUB, EPUB→PDF, HEIC→PDF, DOCX→PDF, JPG→PDF |
| GIF | Video→GIF, MP4→GIF, WEBM→GIF, APNG→GIF, GIF→MP4, GIF→APNG, Image→GIF, MOV→GIF, AVI→GIF |
| Others | Unit Converter `/unit-converter`, Time Converter `/time/cst-to-est`, Archive Converter `/archive-converter` |

### Compress
Video Compressor, MP3 Compressor, WAV Compressor, Image Compressor, JPEG Compressor `/compress-jpeg`, PNG Compressor `/compress-png`, PDF Compressor `/compress-pdf`, GIF Compressor.

### Tools
| Group | Tools | Hosted where |
|---|---|---|
| Video | Crop Video `/crop-video`, Trim Video `/video-trimmer` | freeconvert.com |
| Image | GIF Maker `/gif-maker` | freeconvert.com |
| Image | Resize, Crop, Color Picker, Rotate, Flip, Image Enlarger | **External sister site** `imageresizer.com` (CONFIRMED by href) |
| PDF | Merge `/merge-pdf`, Split `/split-pdf`, Flatten, Resize, Unlock, Rotate, Protect `/password-protect-pdf`, Crop, Organize, Extract images, Page remover, Extract pages | freeconvert.com |
| PDF | Edit, Annotate, E-sign, Create Fillable PDF, PDF Reader | **External** `propdf.com` |
| AI image (promo block) | Background remover, AI image generator, Magic eraser, Generative fill | **External** `clipsnap.com` |
| Collage maker | — | **External** `photojoiner.com` + mobile apps |

### API (marketing + docs)
Job Builder `/api/job-builder`, Docs `/api/v1/`, category API pages (file, image, audio, document, PDF, MP4, video), specific APIs (JPG→PDF, Video→MP3, HEIC→JPG, PDF→JPG, WebP→PNG, PDF→Word, MP4→MP3, WebP→JPG, Word→PDF, **HTML→PDF**, **Website Screenshot**), compression APIs (video, PDF, image).

### Format-specific image converter pages (CONFIRMED list from `/image-converter`)
PPM, AVIF, HEIF, JXL, CBR, CBZ, ART, DDS, PCX, DPX, PSB, TIF, WMZ, ICO, EMZ, HEIC, DJV, EPS, JPEG, TGA, DIB, DJVU, JFIF, PNG, BMP, TIFF, JPG, WebP, ODD, PSD, GIF, SVG and camera RAW: RWL, DCS, DNG, SRW, SRF, CR3, DCR, RW2, X3F, NEF, CRW, DRF, KDC, RAF, CR2, ARW, NRW, K25, SR2, PTX, ORF, PEF + vendor pages (Nikon, Samsung, Kodak, Sony, Pentax, Leica, Panasonic, Sigma, Canon RAW).

Whether each page converts *to* every output format is **UNKNOWN** (output dropdowns not enumerated per page).

## 3. Per-tool detail (inspected tools only)

| Tool | Inputs | Outputs | Options observed | Label |
|---|---|---|---|---|
| PNG→JPG `/png-to-jpg` | PNG (test) | JPG (dropdown "Output: JPG") | Resize Output Image (default "Keep original size"); Background Color (for transparency); Compress Output Image (default "No Compression"); Auto Orient (EXIF); Strip Metadata; Reset all options; Apply from Preset; Save as Preset | CONFIRMED |
| Compress PDF `/compress-pdf` | PDF | PDF | Compression level: No / Low / Medium (default, "good quality") / High; Convert to gray; Apply to All; presets | CONFIRMED (SSR HTML) |
| Video Converter | "60+ formats" (claim) → MP4, MKV, WebM, AVI "and more" | — | Copy says bitrate, resolution "and many other settings" adjustable; panel **not enumerated** | CONFIRMED copy / UNKNOWN options |
| Archive Converter | archives | RAR, ZIP, TAR, GZ, 7Z "and more" (claim) | "Advanced settings (optional)"; claims password-protected archives supported | CONFIRMED copy / UNKNOWN options |
| Crop Video | video | MP4 ("download the cropped MP4") | interactive crop area; batch claimed | CONFIRMED copy |
| Rotate / Unlock PDF | PDF | PDF | Unlock = "PDF password remover" | CONFIRMED copy |
| API docs | — | — | API advanced options: audio (trim, codec, bitrate, channels), video (trim, codecs, bitrate, aspect, resolution), image (dimensions, compression), document (orientation, margins, compression) | CONFIRMED (docs text) |

## 4. Not investigated (UNKNOWN — follow-up list)

- Output dropdown contents for video/audio/document/ebook/archive converters.
- Video/audio advanced-settings panels (exact codec/bitrate/fps values offered).
- Multi-file batch behaviour, per-file vs global settings ("Apply to All" seen).
- Error UX (corrupted file, oversized file, unsupported format).
- Account/dashboard pages (require login — intentionally not accessed).
- Unit/time converters (out of scope for OpenConvert core).
- Exact upload transport of the website (see workflow-analysis.md §3).

The research session was stopped by the founder during a second network-capture pass; these items are recorded rather than guessed.
