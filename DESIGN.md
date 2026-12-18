---
version: alpha
name: PadKeyboard
description: >
  Desktop controller utility for Windows with warm neutral surfaces, a single green accent,
  flat elevation via surface tone shifts, and an 8px spacing grid.

colors:
  primary: "#228047"
  background: "#181817"
  panel: "#201F1E"
  surface: "#262523"
  surface-alt: "#2E2C2A"
  surface-hover: "#34322F"
  border: "#3A3835"
  text: "#F2F0EC"
  text-muted: "#A8A49E"
  accent: "#228047"
  accent-hover: "#1D6E3D"
  accent-text: "#3DB46D"
  on-accent: "#FFFFFF"
  danger: "#C23B3B"
  danger-hover: "#A83232"
  warning: "#D49B35"
  warning-bg: "#332B1D"
  light-background: "#F5F4F2"
  light-panel: "#FFFFFF"
  light-surface: "#ECEAE7"
  light-surface-alt: "#E2DFDA"
  light-surface-hover: "#DAD7D2"
  light-border: "#DAD7D2"
  light-text: "#1C1B1A"
  light-text-muted: "#6B6864"
  light-accent: "#1F7A45"
  light-accent-hover: "#196338"
  light-accent-text: "#19683A"
  light-on-accent: "#FFFFFF"
  light-danger: "#C23535"
  light-danger-hover: "#A52B2B"
  light-warning: "#9A6700"
  light-warning-bg: "#FBF3E0"

typography:
  brand:
    fontFamily: "Segoe UI Variable Text, Segoe UI, sans-serif"
    fontSize: 16px
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: -0.2px
  title:
    fontFamily: "Segoe UI Variable Text, Segoe UI, sans-serif"
    fontSize: 22px
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: -0.4px
  section:
    fontFamily: "Segoe UI Variable Text, Segoe UI, sans-serif"
    fontSize: 13px
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: -0.1px
  body:
    fontFamily: "Segoe UI Variable Text, Segoe UI, sans-serif"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 1.4
  body-bold:
    fontFamily: "Segoe UI Variable Text, Segoe UI, sans-serif"
    fontSize: 13px
    fontWeight: 700
    lineHeight: 1.4
  small:
    fontFamily: "Segoe UI Variable Text, Segoe UI, sans-serif"
    fontSize: 11px
    fontWeight: 400
    lineHeight: 1.35
  mono-key:
    fontFamily: "Consolas, monospace"
    fontSize: 12px
    fontWeight: 700
    lineHeight: 1.2
  cta:
    fontFamily: "Segoe UI Variable Text, Segoe UI, sans-serif"
    fontSize: 15px
    fontWeight: 700
    lineHeight: 1.2

rounded:
  none: 0px
  control: 8px
  pill: 9999px

spacing:
  xs: 8px
  sm: 16px
  md: 24px
  lg: 32px

components:
  primary-cta:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.on-accent}"
    typography: "{typography.cta}"
    rounded: "{rounded.pill}"
    padding: "{spacing.md}"
    height: "44px"
  primary-cta-hover:
    backgroundColor: "{colors.accent-hover}"
    textColor: "{colors.on-accent}"
    typography: "{typography.cta}"
    rounded: "{rounded.pill}"
    height: "44px"
  secondary-button:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    typography: "{typography.small}"
    rounded: "{rounded.control}"
    padding: "{spacing.xs}"
    height: "30px"
  secondary-button-hover:
    backgroundColor: "{colors.surface-hover}"
    textColor: "{colors.text}"
    typography: "{typography.small}"
    rounded: "{rounded.control}"
    height: "30px"
  danger-button:
    backgroundColor: "{colors.danger}"
    textColor: "{colors.on-accent}"
    typography: "{typography.cta}"
    rounded: "{rounded.pill}"
    height: "44px"
  danger-button-hover:
    backgroundColor: "{colors.danger-hover}"
    textColor: "{colors.on-accent}"
    typography: "{typography.cta}"
    rounded: "{rounded.pill}"
    height: "44px"
  sidebar:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.text}"
    typography: "{typography.brand}"
    rounded: "{rounded.none}"
    padding: "{spacing.lg}"
    width: "224px"
  sidebar-item-active:
    backgroundColor: "{colors.surface-alt}"
    textColor: "{colors.accent-text}"
    typography: "{typography.body-bold}"
    rounded: "{rounded.control}"
  sidebar-section:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.text-muted}"
    typography: "{typography.section}"
  status-card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    padding: "{spacing.sm}"
  page-title:
    backgroundColor: "{colors.background}"
    textColor: "{colors.text}"
    typography: "{typography.title}"
  divider-border:
    backgroundColor: "{colors.border}"
    textColor: "{colors.text-muted}"
  key-badge:
    backgroundColor: "{colors.background}"
    textColor: "{colors.text}"
    typography: "{typography.mono-key}"
    rounded: "{rounded.control}"
  overlay-window:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.text}"
    typography: "{typography.small}"
    rounded: "{rounded.control}"
    padding: "{spacing.sm}"
  warning-banner:
    backgroundColor: "{colors.warning-bg}"
    textColor: "{colors.warning}"
    typography: "{typography.small}"
    rounded: "{rounded.control}"
  brand-accent:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-accent}"
---

# PadKeyboard Design System

## Overview

PadKeyboard is a focused Windows desktop utility that turns a laptop keyboard into a virtual Xbox 360 gamepad for Android phone games via scrcpy (USB or Wi-Fi). The interface follows the calm, utilitarian clarity of game launchers and developer tools: warm neutral surfaces, one green accent reserved for the primary action and active state, and zero decorative clutter.

## Colors

All colors use semantic role names (`background`, `panel`, `surface`, `border`, `text`, `text-muted`, `accent`, `accent-hover`, `accent-text`, `on-accent`, `danger`) with paired Dark and Light palettes. Every text-on-surface pair meets at least 4.5:1 contrast (3:1 for large/bold accent indicators).

- **Dark theme (warm neutral)**: `#181817` background, `#201F1E` sidebar/panel, `#262523` card surface, `#3A3835` hairline border, `#F2F0EC` primary text, `#A8A49E` muted text, `#228047` green accent with `#FFFFFF` on-accent text, `#3DB46D` accent-text.
- **Light theme (warm paper)**: `#F5F4F2` background, `#FFFFFF` sidebar/panel, `#ECEAE7` card surface, `#DAD7D2` hairline border, `#1C1B1A` primary text, `#6B6864` muted text, `#1F7A45` green accent with `#FFFFFF` on-accent text, `#19683A` accent-text.

## Typography

A single sans-serif family (`Segoe UI Variable Text`, falling back to `Segoe UI`) establishes hierarchy through size and weight rather than color variety. Headings use slightly tighter letter-spacing (`-0.2px` to `-0.4px`), while keyboard bindings use `Consolas` monospace for unambiguous key legibility.

## Layout

- Fixed `900x560` main window divided into a `224px` left sidebar (`panel`) and a right workspace (`background`).
- All margins, paddings, and gaps follow an `8px` grid (`8px`, `16px`, `24px`, `32px`).
- Modal dialogs and the in-game overlay size dynamically from their content (`update_idletasks`) and pack bottom action bars first so buttons never clip at 125% or 150% DPI scaling.

## Elevation & Depth

Hierarchy is expressed through flat surface tone shifts (`background` -> `panel` -> `surface`) and `1px` hairline borders (`border`). No drop shadows, blur effects, or gradients are used. Interactive feedback uses crisp color changes on hover and press.

## Shapes

- `0px` for full-height structural containers (`sidebar`, main workspace).
- `8px` (`control`) for all cards, inputs, secondary buttons, and keycap badges.
- `9999px` (`pill`) reserved exclusively for the primary `Start`/`Stop` CTA button and the circular `?` help button.

## Motion

Motion is restrained, functional, and respects the Windows "Show animations in Windows" setting (`SPI_GETCLIENTAREAANIMATION`) as well as the in-app Animations toggle.

- **Duration & Easing**: Micro-transitions run in `120–160ms`; page entrances and modal fade-ins cap at `220ms`, all using cubic `ease-out` (`1 - (1 - t)^3`).
- **Allowed Properties**: Color interpolation (hover/press/page fade-in), small vertical/horizontal position shifts (`<= 16px`), and window alpha opacity (`0.0 -> target`).
- **Stagger & Status Pulse**: Home cards stagger in at `30–40ms` intervals. The only repeating animation permitted is a gentle opacity/color pulse on the status dot while state is `Connecting`, stopping immediately once connected or cancelled.
- **Performance Guardrail**: Each animation measures average frame time; if average frame time exceeds `24ms`, that animation is automatically disabled so the UI never stutters.
- **Forbidden Motion**: Bouncing or spring overshoot, repeating decorative glows/shimmers, gradient animations, parallax, typing effects, or continuous idle loops.

## Components

- **Primary CTA (`primary-cta`)**: Pill-shaped `Start` button in `accent` (`on-accent` text); switches to `danger` when `Stop` is shown. Keyboard `Enter`/`Space` activation is disabled so `Enter` (`START` gamepad) never triggers the GUI.
- **Secondary & Keycap Buttons (`secondary-button`, `key-badge`)**: `8px` radius flat controls with `1px` `border`, switching to `surface-hover` on pointer hover.
- **Gamepad Button Icons**: Xbox (`A/B/X/Y`) and PlayStation (`Silang/Bulat/Kotak/Segitiga`) indicators are drawn as monochrome vector line shapes (`Canvas`) matching `text` color, never emoji.
- **In-Game Overlay (`overlay-window`)**: Borderless, semi-transparent, non-activating (`WS_EX_NOACTIVATE`) floating guide that never steals keyboard focus.

## Do's and Don'ts

**Do:**
- Keep all colors, fonts, spacing, and radii centralized in `theme.py`.
- Use short, direct, localized UI labels (`en`/`id`) that explain problems and next steps.
- Reserve `accent` strictly for primary actions and active connection/controller indicators.

**Don't:**
- Never use purple/blue gradients, neon glow effects, glassmorphism, or heavy shadows.
- Never use emoji as icons or decorative filler.
- Never center-align all elements, add uniform decorative cards, or use filler greetings.
- Never hardcode hex colors or pixel spacing outside `theme.py`.
