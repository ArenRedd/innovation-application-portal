# Editorial Paper & Vermilion — Reusable Website Theme (`DESIGN.md`)

> **How to use this file with any AI website builder**
> Upload or paste this document into your AI builder (v0, Lovable, Bolt, Cursor, Claude, ChatGPT, etc.) along with what you want to build (e.g. a SaaS landing page, restaurant site, event microsite, agency page, product catalog, or blog).
>
> **Critical instruction for the AI:** Treat this document strictly as a **visual design system and layout theme** — **NOT** as a portfolio template. Do **not** include portfolio-specific content (no "whoami", no freelancer status, no resume/skills sections) unless the user explicitly asks for them. Adapt every section, headline, icon, and call-to-action to the user's actual domain while preserving the exact colors, fonts, hairline borders, spacing, and editorial rhythm defined below.

---

## 1. Visual Direction & Mood

- **Style:** Swiss editorial / modern print brutalism on warm newsprint paper.
- **Core feel:** Sharp, architectural, high-contrast, restrained, and legible.
- **Key signatures:**
  - Warm off-white **paper** background instead of stark `#ffffff`.
  - Heavy **1px solid ink** horizontal and vertical structural lines forming a visible grid.
  - **Zero drop shadows** and **zero rounded card corners** (`border-radius: 0`).
  - A single electric **vermilion red** accent used deliberately for punctuation dots, section indices, icons, hover fills, italic serif emphasis, one highlight card, and the full-bleed bottom CTA band.
  - High-contrast font pairing: ultra-tight geometric sans (**Manrope**) for display headlines, crisp monospace (**DM Mono**) for metadata/indices/nav, and classic **Georgia italic** for emotional accent words inside display headlines.

---

## 2. Color Palette & Design Tokens

| Token | Hex | Role & Usage |
| :--- | :--- | :--- |
| `--paper` | `#f3f0e9` | Primary page background (warm newsprint cream) |
| `--ink` | `#151515` | Primary text, structural `1px` borders, dark contrast card & mobile nav background |
| `--red` | `#e8362e` | Primary brand accent: punctuation dots, section numbers, icons, hover fills, selection highlight, focus rings, highlight card, full-bleed CTA band |
| `--red-dark` | `#bd221e` | Optional darker accent / pressed state for red surfaces |
| `--muted` | `#6f6c67` | Secondary body copy, timestamps, metadata, captions, header status text |
| `--line` | `#bcb8b0` | Subtle secondary dividers (row separators, vertical hero notes) |
| `--white` | `#fffdf8` | Warm off-white text/icons used on `--red` and `--ink` surfaces |
| `--red-ink` | `#33110f` | High-contrast dark-red section index numeral when placed inside a `--red` band |
| `--white-line` | `rgba(255, 255, 255, 0.55)` | Structural `1px` dividers inside `--red` full-bleed bands |
| `--nav-rule` | `#333333` | Top border rule for the dark mobile bottom navigation bar |

### Selection & Focus States
- **Text selection:** `background: #e8362e; color: #fffdf8;`
- **Keyboard focus ring:** `outline: 2px solid #e8362e; outline-offset: 4px;`

---

## 3. Typography System

### Font Loading
```html
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link
  href="https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap"
  rel="stylesheet"
/>
```

### Font Families
- **Display & Body Sans (`--sans`):** `'Manrope', Arial, sans-serif`
- **Metadata & UI Mono (`--mono`):** `'DM Mono', monospace`
- **Editorial Accent Serif:** `Georgia, serif` (used **only** for `<em>` inside `<h2>` display headings, `font-weight: 400`, `color: var(--red)`)

### Type Scale & Rules

| Element | Font | Size | Line-Height | Tracking | Weight / Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Hero `<h1>` | Manrope | `clamp(4rem, 9.2vw, 9.2rem)` (mobile: `clamp(4rem, 20vw, 6.5rem)`) | `0.79` (mobile `0.77`) | `-0.055em` | Bold/extrabold; trailing period `.` colored `--red` |
| Section `<h2>` | Manrope | `clamp(2.2rem, 4.4vw, 4.5rem)` (mobile: `clamp(2.35rem, 11vw, 3.5rem)`) | `1.02` | `-0.05em` | Accent `<em>` in `Georgia, serif`, regular `400`, `--red` |
| Full-bleed CTA `<h2>` | Manrope | `clamp(2.7rem, 5.7vw, 5.7rem)` (mobile: `clamp(2.7rem, 13vw, 4.2rem)`) | `0.96` | `-0.05em` | White (`--white`) on `--red` background |
| Feature Card `<h3>` | Manrope | `26px` | `1.0` | `-0.045em` | Used inside tri-tone feature/highlight cards |
| Row List `<h3>` | Manrope | `19px` (mobile `16px`) | `1.12` | `-0.035em` | Used inside indexed horizontal list rows |
| Grid Cell `<h3>` | Manrope | `18px` | `1.2` | `-0.03em` | Used inside bordered 3-column cell grids |
| Hero Lead Body | Manrope | `15px` (mobile `13px`) | `1.65` | `0` | Max width `430px` |
| Editorial Body Copy | Manrope | `14px` (mobile `13px`) | `1.75` | `0` | Color `--muted`; `<strong>` in `--ink` |
| Small Card / Row Body | Manrope | `13px` (mobile `12px`) | `1.6`–`1.65` | `0` | Color `--muted` on paper, inherited on dark/red |
| Wordmark | DM Mono | `15px` | `1` | `0.04em` | Weight `600`, uppercase; separator dot `.` in `--red` |
| CTA Link (large) | DM Mono | `clamp(0.95rem, 2vw, 1.6rem)` | `1.2` | `0` | Weight `500`, `text-underline-offset: 7px` |
| Nav / Section Rail / Index / Tags | DM Mono | `10px`–`12px` | `1.45`–`1.75` | `0` | Section indices (`01`, `02`, `A`, `B`, `C`) in `--red`; micro-labels often uppercase |

---

## 4. Layout Grid, Container & Spacing

- **Container (`.shell`):**
  - Desktop/Tablet: `width: min(1240px, calc(100% - 64px)); margin-inline: auto;`
  - Mobile (`≤ 650px`): `width: calc(100% - 36px);`
- **Signature Asymmetric Rail Grid:**
  - Every major section uses a **left metadata rail** (`155px`) + **main content area** (`1fr`), with `gap: 30px`.
  - Hero uses a **3-column rail**: `155px 1fr 200px` (`gap: 30px`, `min-height: 505px`).
  - Tablet (`≤ 850px`): left rail narrows to `115px`; hero becomes `115px 1fr 150px`.
  - Mobile (`≤ 650px`): collapses to a single stacked block layout; `.section-label` sits above content with `margin-bottom: 31px`.
- **Section Separation:**
  - Every section after the hero begins with a full-container hairline: `border-top: 1px solid var(--ink)`.
  - Standard vertical section padding: `52px 0 58px` (mobile: `39px 0`).
- **Spacing Scale:**
  - Tight gaps: `6px`–`8px` (tags, icon + label, status dot)
  - Small gaps: `12px`–`15px` (section index + label, icon + title)
  - Medium gaps: `20px`–`30px` (card padding `22px`, grid gutters `30px`, row padding `25px 0`)
  - Large gaps: `42px`–`55px` (hero rule margin, editorial split gap)

---

## 5. Borders, Radii & Elevation

- **Shadows:** **None.** Flat architectural print aesthetic. No `box-shadow`, no glows, no blur glassmorphism.
- **Border Radius:**
  - Default for all cards, containers, inputs, buttons, tags, and sections: **`0px`** (razor sharp).
  - Circular **only** for:
    - Primary circular arrow action button (`48px × 48px`, `border-radius: 50%`)
    - Status indicator dot (`7px × 7px`, `border-radius: 100%`)
- **Border Hierarchy:**
  - Primary frame/rule: `1px solid var(--ink)` (header bottom, section tops, card grid outer frames & internal dividers, outlined buttons).
  - Secondary rule: `1px solid var(--line)` (list row separators, hero side note divider).
  - Inverted rule (on `--red` band): `1px solid rgba(255, 255, 255, 0.55)`.

---

## 6. Reusable Component Patterns (Domain-Agnostic)

Adapt the content inside these structural components to fit any website type:

### A. Site Header
- Full-width `border-bottom: 1px solid var(--ink)` on `--paper` background; `height: 78px` (mobile `63px`, `position: sticky; top: 0; z-index: 5`).
- Left: monospace **wordmark** with a red separator dot (e.g. `BRAND.CO`).
- Left-center (`margin-left: 42px`, hidden `≤ 850px`): short **status line** with a `7px` red dot (e.g. `Now booking Q1`, `Open daily 9–6`, `Version 2.4 live`).
- Right (`margin-left: auto`): horizontal monospace nav (`gap: 28px`). The **final nav item** is styled as a sharp outlined button (`border: 1px solid var(--ink); padding: 10px 12px`) with a small `arrow-up-right` icon.

### B. Numbered Section Rail (`01`, `02`, `03`...)
- Pairs a `--red` two-digit monospace index (`01`, `02`...) with a short uppercase 2-line monospace label beside it (`gap: 12px`, `font: 11px/1.45 var(--mono)`).
- On mobile hero, collapse into a single inline row with a red `/` separator.

### C. Hero Section
- 3-column grid: left numbered kicker (`155px`), center display headline (`1fr`), right vertical metadata note (`200px`, `border-left: 1px solid var(--line)`).
- Above `<h1>`: small monospace prefix/prompt line (`12px`, `--muted`) with its first character highlighted in `--red`.
- `<h1>`: massive tight-tracked headline ending with a `--red` period `.`.
- Bottom row (`border-top: 1px solid var(--ink); margin-top: 42px; padding-top: 15px`): concise value statement on the left (`max-width: 430px`) and a **circular arrow button** (`.circle-link`) on the right.

### D. Editorial Split Statement
- Left rail (`155px`) + 2-column content (`1.07fr .93fr`, `gap: 55px`).
- Left column: large `<h2>` mixing upright Manrope with a `Georgia italic` `--red` phrase.
- Right column: 1–2 concise body paragraphs in `--muted` with key terms emphasized in `--ink`.

### E. Indexed Horizontal Row List
- Top border `1px solid var(--ink)`; each row separated by `border-bottom: 1px solid var(--line)` (`padding: 25px 0`).
- 4-column grid: `62px` red index (`01`, `02`, `03`) | `1.12fr` icon (`--red`, `22px`) + title | `1fr` muted description | `45px` square outlined arrow button (`39px × 39px`).
- Great for: features, services, pricing tiers summary, menu categories, process steps, or docs chapters.

### F. Bordered Cell Grid (3-Column Equal Box)
- Outer frame: `border: 1px solid var(--ink)`, `gap: 0`.
- Internal cells separated by `border-right: 1px solid var(--ink)` (stacks vertically with `border-bottom` on mobile).
- Each cell (`min-height: 228px; padding: 22px; flex-direction: column`): top-left red letter/code (`A`, `B`, `C`), bottom-aligned bold title + monospace line list in `--muted`.
- Great for: specs, capabilities, ingredients, metrics, pillars, or schedule blocks.

### G. Tri-Tone Contrast Card Grid
- Asymmetric 3-column grid: `1.08fr 1fr 1fr`, `gap: 0`, wrapped in `1px solid var(--ink)` with internal vertical hairlines.
- Alternating surface contrast (left → right):
  1. **Red Card:** `background: var(--red); color: var(--white);`
  2. **Ink Card:** `background: var(--ink); color: var(--white);`
  3. **Paper Card:** `background: var(--paper); color: var(--ink);`
- Each card (`min-height: 312px; padding: 22px; flex-direction: column`): top row with uppercase monospace label + icon (`20px`), lower section pushed down with `margin-top: auto` containing `26px` title, short body copy (`max-width: 270px`), and **sharp outlined tags** (`font: 10px var(--mono); border: 1px solid currentColor; padding: 5px 7px;`).

### H. Full-Bleed Accent CTA Band
- Edge-to-edge `background: var(--red); color: var(--white); padding: 52px 0 0;`.
- Uses the same inner `.shell` rail grid (`155px 1fr`), with the section index numeral switched to `#33110f` for readable contrast on red.
- Top block: huge white `<h2>` + large underlined monospace primary action link with `arrow-up-right` icon (`border-bottom: 1px solid rgba(255,255,255,0.55); padding-bottom: 47px`).
- Bottom strip: 3-column quick-link grid (social, email, phone, location, docs, etc.) separated by `1px solid rgba(255,255,255,0.55)`, each cell displaying a small monospace label above a bold monospace value and bottom-right arrow icon.

### I. Minimal Footer & Mobile Bottom Navigation
- **Footer:** `min-height: 65px`, flex row, `10px` monospace `--muted`. Left copyright, right secondary note + `BACK TO TOP ↑` anchor link.
- **Mobile Bottom Nav (`≤ 650px`):** fixed full-width 4-column bar (`height: 67px; background: var(--ink); border-top: 1px solid #333; z-index: 10;`). Centered icon (`17px`) + `9px` monospace label in `--white`; active item highlighted in `--red`. Add `padding-bottom: 70px` to `body` on mobile so content is never obscured.

---

## 7. Iconography

- **Library:** [Lucide Icons](https://lucide.dev/) (clean, uniform geometric stroke icons).
- **Sizes:**
  - Footer / tiny inline arrows: `13px`
  - Nav / link arrows: `14px`–`17px`
  - Large circular button / card header icons: `20px`
  - List row feature icons: `22px` (colored `--red`)

---

## 8. Interaction, Motion & Accessibility

- **Smooth scrolling:** `html { scroll-behavior: smooth; }`.
- **Hover transitions:** Fast, crisp `0.2s` color/background transitions (no bouncy springs or heavy parallax):
  - Text nav links: ink → `--red`.
  - Outlined arrow buttons & `.circle-link`: invert cleanly to `background: var(--red); border-color: var(--red); color: var(--white);`.
  - Links inside the red CTA band: `opacity: 0.78`.
- **Mobile active link highlight:** Use `IntersectionObserver` (`rootMargin: '-35% 0px -55% 0px'`, `threshold: 0`) to toggle an `.active` class on `.mobile-nav a` (and style `.mobile-nav a.active { color: var(--red); }`) as sections scroll into view.
- **Reduced motion:**
  ```css
  @media (prefers-reduced-motion: reduce) {
    html { scroll-behavior: auto; }
    * { transition: none !important; }
  }
  ```

---

## 9. Responsive Breakpoints Summary

| Breakpoint | Key Changes |
| :--- | :--- |
| `> 850px` (Desktop) | Full `155px` left rail, 3-column hero (`155px 1fr 200px`), header status visible, 3-column card/cell grids |
| `≤ 850px` (Tablet) | Left rail narrows to `115px`, hero `115px 1fr 150px`, editorial split stacks to 1 column, header status hidden |
| `≤ 650px` (Mobile) | Sticky header (`63px`), desktop nav hidden, fixed dark bottom mobile nav (`67px`), all sections & grids stack to 1 column, hero side note flips to top-bordered horizontal row, container margins shrink from `32px` to `18px` per side |

---

## 10. Strict Do's & Don'ts for AI Builders

### DO
- Use `#f3f0e9` warm paper as the main canvas and `#e8362e` as the primary accent.
- Keep `border-radius: 0` on cards, boxes, tags, buttons, and bands (circles only for the circular arrow CTA and tiny status dot).
- Use `1px` solid `#151515` hairlines to construct the layout grid instead of drop shadows or colored card backgrounds.
- Pair **Manrope** (tight negative tracking) with **DM Mono** (labels, nav, indices, tags) and **Georgia italic** (one or two red accent words in `<h2>`).
- Maintain the numbered section rail (`01`, `02`, `03`...) on desktop for editorial continuity.

### DON'T
- **Don't** turn this into a portfolio unless explicitly asked — replace all content with the user's domain.
- **Don't** add gradients, glassmorphism, drop shadows, soft rounded pills, or floating blobs.
- **Don't** introduce extra brand colors (blues, purples, greens) — stick strictly to Paper, Ink, Vermilion Red, Muted Gray, and Warm White.
- **Don't** use pure `#ffffff` as the page background or pure `#000000` for body ink.

---

## 11. Starter CSS Tokens

```css
:root {
  --paper: #f3f0e9;
  --ink: #151515;
  --red: #e8362e;
  --red-dark: #bd221e;
  --muted: #6f6c67;
  --line: #bcb8b0;
  --white: #fffdf8;
  --red-ink: #33110f;
  --white-line: rgba(255, 255, 255, 0.55);
  --mono: 'DM Mono', monospace;
  --sans: 'Manrope', Arial, sans-serif;
}

*, *::before, *::after { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font-family: var(--sans);
  -webkit-font-smoothing: antialiased;
}
::selection { background: var(--red); color: var(--white); }
:focus-visible { outline: 2px solid var(--red); outline-offset: 4px; }
```
