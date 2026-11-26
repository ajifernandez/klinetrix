# Frontend theme and sidebar readability

- On first visit, use the light theme regardless of the operating system preference. Respect a valid theme explicitly saved by the user in `localStorage` (`telemed-theme`).
- Keep the theme toggle available; changing the default must not remove dark mode or override a saved user preference.
- The application sidebar uses a dark surface. Section headings such as “Atención” and “Recepción” should remain easy to scan: use at least 12px text, semibold weight, and a high-contrast color such as `text-surface-200`.
- Tailwind's current `surface-200` token is `#e2e8f0`, computed as `rgb(226, 232, 240)`; Cypress color assertions must match the token actually applied, not a guessed neighboring shade.
- Cover both theme initialization and saved preference in Cypress. When changing sidebar title styling, retain a regression for computed size, weight, and color.