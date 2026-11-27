# Responsive design

Mobile-first at 390px; enhancements at 760px. Verified at 390 (touch emulation) and 1280 with no horizontal scroll on core pages.

| Aspect | Mobile (<760) | Desktop (>=760) |
|---|---|---|
| Primary nav | Bottom tab bar (4), 56px high | Top nav (5) |
| Staff nav | Chip row | Left sidebar |
| Results | Single column cards, assumptions collapsible | Same cards at max 1200px; 2/3-column grids for tiles |
| Tables | Horizontal scroll container (`.tw`) with cards for key lists | Full tables |
| Forms | Full-width fields, 44px+ targets, numeric keyboards (`inputmode`) | Two-column assumption grid |
| Data use | No images, system fonts, inline SVG; whole prototype ~100 KB | Same |
| Charts | Re-drawn at 420x260 viewBox so labels stay legible | Scales up |

The mobile experience is a distinct three-step flow with a persistent tab bar and thumb-reach CTAs, not a squeezed desktop. Staff tools are desktop-first; staff pages remain usable on mobile via chips and scrolling tables.
