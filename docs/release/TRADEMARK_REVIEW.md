# Trademark review: "OpenConvert" (preliminary)

**Status: BLOCKED. This is a preliminary engineering search, not a clearance opinion.** It does not establish availability or registrability. A qualified trademark professional must verify it (in India first) before the name is used publicly or any application is filed. Until then, *OpenConvert* is a **working product name**. No application has been filed, no domain bought and nothing announced.

## 1. Searches performed (2026-11-30)
| # | Database / source | Search | Result |
|---|---|---|---|
| 1 | **WIPO Global Brand Database** (branddb.wipo.int; 77.9 million records from 90 data sources at the time of search) | Brand name *contains* `openconvert` | **6 records**, all **"INTELLASERT OPENCONVERT"** (Bell & Howell Mail and Messaging Technologies / Bowe Bell + Howell, USA), Nice class 9, and all **expired or ended**: EU 001340967 (expired 2009-10-12), Norway 199910385 (ended), USA 75683885 (ended 2009-05-23), Canada 1032058 (ended), Japan 4415204 (expired 2010-09-08), Mexico 838262 (expired 2009-10-15) |
| 2 | WIPO Global Brand Database | Brand name *phonetic* `openconvert` | No results |
| 3 | WIPO Global Brand Database | Brand name *contains* `open convert` | 29,537 records. The engine matches either word (mainly "CONVERT" marks, e.g. FR 3042239, AU 1351630, AU 677284), so this search is not meaningful without class filtering |
| 4 | WIPO Global Brand Database | Exact expression `open convert`, fuzzy variants, class filters 9/42 | **Not completed.** The service started refusing requests from this session (HTTP 401) |
| 5 | **USPTO Trademark Search** (tmsearch.uspto.gov) | `openconvert` | **Could not be performed.** The site's AWS WAF bot-challenge script did not load in this environment, so every query (even the control "adobe") returned "No results". That is not evidence of absence. Not bypassed |
| 6 | **IP India public search** (tmrsearch.ipindia.gov.in) | — | **Could not be performed.** Access requires login with a one-time password sent to an email or mobile number, plus a CAPTCHA. Personal details may not be entered on the founder's behalf, and CAPTCHAs may not be solved by automation |
| 7 | GitHub (repository search API) | Repositories named like `openconvert` | **38 repositories.** Several are **in the same field**; see section 2 |
| 8 | General web search | "OpenConvert" / "Open Convert" / "OpenConverter" + converter | Same projects as #7; also "Open Conversion Framework" and "Open Conversion Toolkit" (SourceForge, file-conversion frameworks) and "OpenConv 2" (Mac App Store) |

## 2. Similar names in use (unregistered or common-law use, found 2026-11-30)
| Name | Where | What | Activity |
|---|---|---|---|
| **OpenConvert** | GitHub organisation `OpenConvert` (created 2024-10-10), repository `OpenConvert-desktop`, website `openconvert.github.io/website` | "All in one **offline file converter**", GPL-3.0 | Created 2024-10-24, last push 2026-03-17 |
| **OpenConverter** | `OpenConverterLab/OpenConverter` | Cross-platform converter built on FFmpeg/Qt | 75 stars, active (push 2026-11-23) |
| OpenConvert | `notedge/OpenConvert` | Document conversion (Word/Markdown/EPUB) | push 2026-11-19 |
| OpenConvert | `donalaaaaaaa/OpenConvert` | 100% offline Android file-conversion hub | created 2026-08 |
| openconvert | `fabri-blasio/openconvert` | "private, local-first file conversion" | created 2026-09 |
| OpenConvert | `gr591/OpenConvert` | "Universal file converter" | 2026-04 |
| OpenConvert | `instituutnederlandsetaal/OpenConvert` | Text-to-corpus conversion (TEI/FoLiA) | 2015–2022 |
| openconvert | `acenta-ai/openconvert` | AI-agent file conversion | 2025 |

**Engineering assessment (not legal advice).** The name is in active use by several unrelated projects for the **same kind of product** (offline / private file conversion). One of them has used it since October 2024, earlier than this project. The GitHub organisation name `OpenConvert` is taken.

"Open" + "convert" is also largely **descriptive** of an open-source converter. Descriptive marks are typically hard to register and to enforce: Trade Marks Act 1999 (India), s.9(1)(b), and comparable rules elsewhere.

Both points are significant risks. Confusion with existing projects is likely, and protection may be weak even if a registration were obtained. The founder should consider a **more distinctive name** before launch.

## 3. Classes to investigate (Nice Classification; to be verified by a professional)
| Class | Why it is relevant |
|---|---|
| **9** | Downloadable software: the Windows desktop app and installers |
| **42** | SaaS / non-downloadable software, i.e. the hosted web conversion service; also software design and development |
| 35 or 41 | Only if the brand is used for advertising, business services or training. Probably not needed |
| 38 | Probably not: no telecommunications service is offered |

## 4. Markets to cover
1. **India**: IP India register, including pending applications and *well-known marks*.
2. USA (USPTO) and EU (EUIPO / TMview): the largest expected user bases of an English-language OSS desktop app.
3. Any market where the founder plans marketing or a hosted service. WIPO's Madrid System can extend an Indian application internationally.

## 5. Requirements for professional review
A qualified trademark attorney or agent should:
- run full searches with class filters 9 and 42 in India, USA, EU (and others chosen), covering **identical, phonetic and visual** variants: OPENCONVERT, OPEN CONVERT, OPENCONVERTER, OPEN-CONVERT, OPNCONVERT, OPENKONVERT;
- assess descriptiveness/distinctiveness;
- assess the risk from prior unregistered users (section 2): passing off in India, common-law rights in the USA;
- advise whether to clear, modify or replace the name.

## 6. Recommended next steps (founder)
1. Book a trademark professional in India. Share this document as a starting point.
2. Meanwhile, shortlist 3–5 **distinctive** alternative names. Have each pre-screened with the same searches (WIPO GBD, IP India, USPTO, GitHub, web).
3. Do not buy domains, create social accounts or announce the name until clearance. The GitHub org `OpenConvert` is already taken by another project.
4. Record the decision in `PROJECT_STATUS.md` and update brand assets only after clearance.
