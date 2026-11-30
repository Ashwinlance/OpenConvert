# Codec patent review: FFmpeg in OpenConvert

**Status: BLOCKED. Qualified intellectual-property counsel must review this before any binary is distributed.** This document is an engineering inventory with pointers to public sources. It is **not legal advice**:
- It does not say that any codec is free of patents.
- It does not say that removing a component removes every concern.
- It does not state what licences OpenConvert needs.

Copyright licences (GPL, LGPL, BSD) and patent rights are separate questions. A GPL-compliant binary can still practise patents that need a licence.

## 1. What is being assessed
The FFmpeg binary that the desktop app will distribute is OpenConvert's own build: `ffmpeg 7.1.5-openconvert` (`infrastructure/ffmpeg`). Its complete capability lists, generated from the binary itself, are in:
- `docs/release/inventory/ffmpeg-capabilities-selfbuilt.txt`: 190 encoders, 504 decoders, 177 muxers, 355 demuxers, 474 filters;
- `docs/release/inventory/ffmpeg-capabilities-gyan-7.1-essentials.txt`: the third-party binary in the M5 test installer, for comparison (225 encoders, 528 decoders).

The Docker image uses Debian's FFmpeg 7.1.5 (`docker-ffmpeg-buildconf.txt`). Its codec set is broader and is not separately inventoried here.

### 1.1 Codecs commonly associated with patent pools: present in the self-built binary
"Encode" means OpenConvert can create files in that format; "decode" means it can read them.

| Format | Encoder in binary | Decoder in binary | Offered by OpenConvert's UI | Pool or licensor publicly associated with it (see sources) |
|---|---|---|---|---|
| H.264 / AVC | libx264 (x264) | native h264 | encode **yes** (MP4/MOV/MKV/AVI default) | Via LA AVC/H.264 [1] |
| H.265 / HEVC | libx265 (x265) | native hevc | encode **yes** (option) | Access Advance (HEVC Advance; also administers the former Via LA HEVC/VVC pool) [2] |
| H.266 / VVC | — | native vvc | decode only | Access Advance VVC Advance [2] |
| AAC (incl. LATM) | native aac | native aac, aac_latm | encode **yes** (MP4/MOV/MKV/M4A/AAC default) | Via LA AAC; bilateral licensors exist [3][4] |
| AC-3 / E-AC-3 | native ac3, eac3 | native | not offered as output, but present | Dolby (licensor) |
| MPEG-2 Video | native mpeg2video | native | not offered as output, but present | historical MPEG-2 pool. Many patents are reported expired; counsel to confirm |
| MPEG-4 Part 2 | native mpeg4 | native | encode **yes** (AVI default) | Via LA MPEG-4 Visual [5] |
| VC-1 / WMV3, WMA, AMR-NB/WB, DTS, TrueHD | some native encoders (dca, truehd, wmav2) | native decoders | not offered as output | various |
| MP3 | libmp3lame | native mp3 | encode **yes** | The Fraunhofer/Technicolor MP3 licensing programme ended in April 2017 after the main patents expired. Fraunhofer notes that implementation-specific patents may still exist [6] |
| VP8 / VP9 | libvpx-vp9 | native vp8, vp9 (+ libvpx) | encode **yes** (WebM) | Google's royalty-free WebM patent grant (libvpx `PATENTS`), with a defensive termination clause [7]. Sisvel runs a VP9 pool for some third-party patents [8] |
| AV1 | libaom-av1 | libaom-av1, native av1 | encode **yes** (option) | AOMedia Patent License 1.0 (royalty-free, defensive termination) [9]. Sisvel runs an AV1 pool [8]. Third-party litigation over AV1 has been reported (2026) [10] |
| Opus | libopus | native opus | encode **yes** | Royalty-free licences from Xiph.Org, Broadcom and Microsoft. Other companies filed IETF disclosures. Xiph states its counsel's view that those are not needed [11] |
| Vorbis, FLAC, PCM, GIF, PNG | yes | yes | yes | No pool identified in this review. **This is not a statement that none exists.** |

**Removed** compared with the third-party build:
- hardware and OS encoders: NVENC, AMF, QSV, MediaFoundation, VAAPI and D3D12 (`h264_*`, `hevc_*`, `av1_*`, `aac_mf`, `ac3_mf`, `mp3_mf`);
- every network protocol;
- unused external libraries: Xvid, Theora, AMR, GSM, Speex, VMAF, AviSynth, SRT, libssh, ZMQ, GnuTLS and others.

This narrows the attack surface and the component list. **It does not settle the patent questions above.** Native H.264, HEVC and AAC remain.

## 2. Distinguishing the activities (for counsel)
| Activity | Who | Relevant? |
|---|---|---|
| **Distributing** a binary containing encoders/decoders | OpenConvert, when publishing the installer or Docker image | Pool licences are typically priced per distributed unit and also cover software ([1], [3], [2]) |
| **Encoding** by end users (creating H.264/HEVC/AAC files) | Users on their own machines | Pool terms distinguish encoders from decoders |
| **Decoding** user files | Users | Same: decoder licences |
| **Hosted conversion** (web mode) | The operator of a server | A service, not a distributed copy. Pool terms differ for services and content; counsel to assess |
| **Source distribution** (AGPL source, FFmpeg Corresponding Source) | OpenConvert | Usually treated differently from binaries; counsel to confirm |

## 3. Public facts relevant to the decision (from the sources below)
- Via LA's published AVC briefing describes royalties per encoder/decoder unit, with a free tier: no royalty for the first 100,000 units per year per legal entity [1]. The definitive terms are only in the licence agreement itself.
- Via LA's AAC programme says end-user encoder/decoder products need a patent licence. It notes that open-source implementations may require licences from the relevant patent holders [3].
- In India, the Delhi High Court has enforced **AAC standard-essential patents**:
  - In *Dolby v. Lava* (order of 10 July 2025), the court ordered a pro-tem security deposit of about ₹20 crore and allowed past royalties on expired patents [4].
  - It earlier ordered per-unit deposits in Dolby's suits against Oppo and Vivo [4].
  - Codec patents are therefore **actively enforced in India**, the first intended market.
- India's Patents Act s.3(k) excludes "computer programme per se". Since *Ferid Allani* (Delhi HC), computer-related inventions with a technical effect can be patented [12]. How this applies to codec patents is for counsel.
- HEVC licensing changed in 2025–2026: Access Advance acquired the Via LA HEVC/VVC programme and announced new deadlines and rate changes [2].

## 4. Distribution strategies
| | A. Distribute the current self-built FFmpeg (H.264, HEVC, AAC and others included) | B. Restricted build, defined by counsel's advice | C. No bundled FFmpeg; use the user's own installation |
|---|---|---|---|
| Technical work | Done (this milestone) | Small: remove encoders/decoders with `--disable-encoder=…`/`--disable-decoder=…`, rebuild, re-test. The app already hides codecs whose encoder is missing | Small: a build switch to omit the binary. The engine already uses an `ffmpeg` on PATH (version ≥ 6) and offers only the codecs that binary has. **Not built or tested in M5** |
| Conversions available | All current ones | Depends on what is removed. Removing H.264/AAC **decoders** would make most phone and camera videos unreadable. Removing only **encoders** keeps reading but drops MP4-H.264/AAC output (WebM/VP9/Opus/AV1 remain) | None until the user installs FFmpeg. After that, whatever their build supports |
| Patent exposure of the **distributor** | Highest of the three; covered only by licences, if obtained | Reduced as far as counsel's list goes. Never "eliminated" by this alone | Lowest for OpenConvert's distribution; shifts to whoever supplies the user's FFmpeg |
| Copyright / GPL obligations | Corresponding Source (prepared, `FFMPEG_SOURCE_DISTRIBUTION.md`) | Same, for the restricted build | None for FFmpeg (not distributed) |
| User experience | Works out of the box | Works out of the box for the formats kept | Extra installation step; clear in-app guidance needed (the engines page already shows "FFmpeg not installed") |
| Commercial impact | Possible per-unit royalties above free tiers (pool terms). Free distribution may still count units | Lower or none, depending on scope | None for codecs |

## 5. Recommended interim technical configuration (pending counsel)
1. **Do not publish binaries** (installer or Docker image) until counsel has answered section 6.
2. Keep the **self-built, minimised FFmpeg** as the engineering baseline. It has:
   - complete Corresponding Source;
   - no network protocols and no hardware encoders;
   - only the external libraries the app uses.
3. Prepare the switches for **B** and **C** as soon as counsel's answer is known. Both are small, reviewable changes. Don't guess which components to remove before then.
4. The hosted web mode is not offered publicly; no change needed now.

## 6. Questions for a qualified IP lawyer
1. For a **free, open-source desktop app distributed worldwide (India first)**, does distributing an installer that contains H.264, HEVC, AAC, MPEG-4 Part 2, AC-3/E-AC-3 encoders and/or decoders require patent licences? From which pools or licensors? In which countries?
2. Do the **free tiers** in the AVC or AAC programmes apply to a no-charge download, and how are "units" counted for downloads and updates?
3. Is the risk materially different for **decoders only** versus **encoders and decoders**? Would a decode-only configuration for the pooled formats be advisable?
4. Given *Dolby v. Lava* and related orders, what is the **India-specific** exposure for an Indian individual or entity distributing such software, including through foreign hosting (e.g. GitHub)?
5. Do the royalty-free grants for **VP8/VP9 (Google), AV1 (AOMedia) and Opus** adequately cover OpenConvert's use? What is the significance of the **Sisvel** VP9/AV1 pools and of reported AV1 litigation?
6. Does **MP3** encoding/decoding raise any remaining patent concern in the target markets after the 2017 end of the Fraunhofer/Technicolor programme?
7. For the **Docker image** (Debian FFmpeg with a broader codec set) and a possible **hosted** service, what differs from the desktop installer?
8. Does option **C** (the user installs FFmpeg) shift the exposure as expected, and is it acceptable to *recommend* a specific third-party FFmpeg build?
9. Should OpenConvert carry a **patent notice** for users (e.g. "you may need a licence to use certain formats in your jurisdiction")? With what wording?

## Sources (accessed 2026-11-30)
1. Via LA, *AVC Patent Portfolio License Briefing*: https://via-la.com/wp-content/uploads/2025/09/avcweb.pdf
2. Access Advance: HEVC Advance scope and 2026 rate-deadline announcement: https://accessadvance.com/topic-what-do-we-license/, https://accessadvance.com/2026/01/27/access-advance-extends-hevc-advance-rate-increase-deadline/
3. Via LA, *Advanced Audio Coding (AAC)* programme and FAQ: https://www.via-la.com/licensing-2/aac/
4. Delhi High Court, *Dolby v. Lava* (10 July 2025), as reported by LiveLaw and BananaIP: https://www.livelaw.in/high-court/delhi-high-court/delhi-high-court-explains-scope-of-pro-tem-orders-in-patent-infringement-suit-by-mobile-company-lava-297804, https://www.bananaip.com/intellepedia/?p=144811
5. Via LA, *MPEG-4 Visual*: https://www.via-la.com/licensing-2/mpeg-4-visual/
6. Fraunhofer IIS, *mp3*: https://www.iis.fraunhofer.de/en/ff/amm/consumer-electronics/mp3.html, and audio blog: https://www.audioblog.iis.fraunhofer.com/?p=1034
7. libvpx `PATENTS` (WebM additional IP rights grant), shipped in `licenses/ffmpeg/licenses/libvpx/PATENTS`
8. Sisvel, *Video coding platform (AV1/VP9)*: https://sisvel.com/licensing-programmes/audio-and-video-coding-decoding/video-coding-platform-av1
9. Alliance for Open Media Patent License 1.0: https://aomedia.org/license/patent-license/ (also shipped as `licenses/ffmpeg/licenses/libaom/PATENTS`)
10. Reports of Dolby v. Snap over AV1 (March 2026), e.g. https://www.techspot.com/news/111865-dolby-sues-snap-over-video-compression-patent-claims.html
11. Opus licensing: https://opus-codec.org/license/
12. Invest India, *Evolution of patentability of computer-program based innovations in India through Ferid Allani*: https://www.investindia.gov.in/team-india-blogs/evolution-patentability-computer-program-based-innovations-india-through-ferid
