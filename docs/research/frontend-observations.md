# FreeConvert — Frontend Observations

Only publicly delivered resources were inspected. No proprietary code was copied; this file records *what* technologies are visible, not their source.

## Technology

| Finding | Label | Evidence |
|---|---|---|
| Nuxt 2 (server-rendered) | CONFIRMED | `window.__NUXT__` with `serverRendered`, `routePath`, `__i18n`; assets under `/_nuxt/<build-id>/` |
| Vue 2.7.15 | CONFIRMED | `$nuxt.$root.constructor.version` |
| Build ID `202611240732-582` (timestamped deploys) | CONFIRMED | Chunk path |
| ~60+ JS chunks on a converter page | CONFIRMED | `document.scripts` |
| Grid breakpoints 576/768/992/1200 px plus many custom ones (320, 480, 1024, 1280, 1340, 1440, 1600) | CONFIRMED | CSSOM media rules |
| Bootstrap-style grid | INFERRED (breakpoints match Bootstrap 4/5) | — |
| Typeface: Overpass | CONFIRMED | `document.fonts` |
| Source maps | UNKNOWN (not requested) | — |
| Cloudflare in front (RUM beacon, `/cdn-cgi/rum`) | CONFIRMED | Requests + `__cfBeacon` |
| Sentry error reporting | CONFIRMED | `window.__SENTRY__` |
| Analytics: Google Tag Manager/GA4, Microsoft Clarity, custom "bydata" script on S3 | CONFIRMED | Script URLs |
| Ads: Google Publisher Tag, Prebid, Amazon APS, Confiant, ID5, Lotame, Criteo sync | CONFIRMED | Script/iframe URLs |
| Consent: Google Funding Choices with TCF / USP / GPP APIs | CONFIRMED | `__tcfapi`, `__uspapi`, `__gpp` globals |
| In-app bug reporter (birdeatsbug) | CONFIRMED | Script URL, "Report a Bug" button |

## UI component inventory (observed)

| Component | Behaviour |
|---|---|
| Mega-menu | Nested Convert / Compress / Tools / API menus; collapses to a slide-in panel at narrow widths (observed in the narrow browser pane) |
| Upload box | Large drop zone, primary "Choose Files" split button with source menu (device, cloud drives, URL), size-limit hint, rights disclaimer |
| File row | Name, human size, output-format dropdown, settings gear, per-row status |
| Advanced settings | Collapsible "Advanced settings (optional)" section, grouped options, Reset / Apply from Preset / Save as Preset / Apply to All |
| Output suggestions | "Suggest an output file format for .png files" control |
| Status | Text states ("Creating Job", "Done"); download + "Convert More" |
| SEO content | Every tool page has How-to steps, feature blurbs, format explainers, related tools |

## Takeaways for OpenConvert (patterns, not assets)

- **Keep:** one universal upload→configure→convert→download layout reused by every tool; presets; "apply to all" for batches; per-format explainer pages for discoverability.
- **Improve:** zero third-party trackers/ads by default (privacy is a core principle); a light bundle (FreeConvert loads >60 chunks plus ~20 ad/analytics hosts); visible per-file progress percentage from real engine progress (FFmpeg `-progress`), not only text states; keyboard-accessible menus.
- **Do not copy:** branding, Overpass/colour scheme, copy text, illustrations.
