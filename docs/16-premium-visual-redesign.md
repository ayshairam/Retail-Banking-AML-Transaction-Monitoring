# 16 · Premium visual redesign (2 December 2026)

A frontend-only restyle. No route, endpoint, database field, permission, AML rule, ML model, AI prompt or Docker setting was changed. Backend code is untouched.

## Design system
| Token | Value | Use |
|---|---|---|
| ground / surface / surface-2 | #08090A / #101114 / #17191D | page, cards, inputs |
| gold / gold-light | #D6B36A / #E9C982 | eyebrows, active nav, highlighted headline words, icon chips |
| lime | #C6FF00 | primary call to action, public footer, focus ring |
| ink / muted | #F5F3EE / #A3A3A0 | text |
| line | rgba(255,255,255,0.10) | borders |
| risk colours | critical #F0524F · high #FF7A45 · medium #F2AE40 · low #34C38F | badges, bars, charts |

Type: Cormorant Garamond (serif headlines, gold italic accent words) and Manrope (UI and numbers).
Tints are inverted so existing `bg-x-50 text-x-700` badge pairs stay readable on black. HIGH and CRITICAL never use green or neutral colours.

## What changed
- `tailwind.config.js`, `index.css`, `index.html`: tokens, fonts, dark base, `.panel-steel`, `.gold-rule`, `.text-gold-grad`.
- `components/ui`: pill buttons (lime primary, gold, secondary), serif page headers, stat cards, badges, modal, tabs, score bars.
- `components/charts`: gold / steel series, risk severity palette, dark grids and tooltips.
- `components/GoldArt.jsx` (new): original SVG metallic illustrations (vault, medallion, blocks, shield, layer stack). No third-party artwork.
- Layouts: black/gold sidebar, translucent header, lime public footer with disclaimer.
- Public pages: landing, about, platform, security, login, register, password reset, 404/403.
- Dashboards: customer home hero, compliance command-centre hero and account cards use the black, gold and steel treatment. All values still come from the API.

## Verification (2 December 2026)
- Backend `pytest`: 70 passed. Frontend `vitest`: 14 passed. `vite build`: succeeds.
- Every route for customer, compliance officer and admin was opened in Chromium at 1440 px, plus phone (390 px) and tablet (768 px) samples: no console errors or failed API calls.
- Typing focus test on transfer form, new-case modal and new-staff-user modal: focus kept on every keystroke.
- AI report review: author's Review button disabled; admin approve (with edit) and reject both succeed, report locks, toast shown. Temporary test reports were deleted afterwards.
- Role access: anonymous → login; customer → 403 on compliance/admin; compliance → 403 on admin; API returns 401/403 as before.
