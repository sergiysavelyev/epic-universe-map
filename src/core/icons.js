/* Parkloop's own icon set: drawn for this app (no third-party icon packs; Sergiy 2026-12-16).
 * Line art in the style Sergiy picked (2026-12-16, from his roller coaster sample): thin round strokes, a little detail.
 * Drawn on a 48 x 48 grid; inner() scales it into the 24 x 24 boxes the app uses, so a wrapper stroke-width
 * is in 48-grid units (2 = the standard line). currentColor throughout, so one set reads the same on the stop strip,
 * the map Search, My day and Home. No DOM: PARKICON.svg(name, size) returns markup; PARKICON.inner(name) the shapes;
 * PARKICON.art(name) the raw 48-grid shapes (the map canvas draws those). Same file for the web app and the mobile apps.
 */
const PARKICON = (() => {
const GRID = 48;
const P = {
  // a coaster: twin rails, a car with two riders on the first hill, a loop, a second hill, the frame on the ground
  ride: '<g transform="translate(0 -3)"><path d="M2.90 27.22 L3.01 27.06 L3.14 26.87 L3.30 26.63 L3.48 26.35 L3.68 26.04 L3.90 25.71 L4.14 25.36 L4.39 25.00 L4.65 24.64 L4.92 24.28 L5.20 23.93 L5.49 23.59 L5.80 23.27 L6.11 22.98 L6.41 22.73 L6.72 22.50 L7.03 22.28 L7.34 22.07 L7.67 21.87 L8.00 21.68 L8.33 21.51 L8.67 21.34 L9.01 21.19 L9.36 21.06 L9.71 20.94 L10.06 20.83 L10.41 20.74 L10.77 20.67 L11.12 20.62 L11.47 20.58 L11.83 20.56 L12.18 20.56 L12.53 20.58 L12.88 20.61 L13.23 20.65 L13.58 20.71 L13.92 20.79 L14.26 20.88 L14.60 20.99 L14.93 21.10 L15.26 21.24 L15.58 21.38 L15.90 21.54 L16.21 21.72 L16.52 21.90 L16.82 22.10 L17.11 22.31 L17.40 22.54 L17.69 22.77 L17.97 23.02 L18.24 23.27 L18.52 23.54 L18.79 23.82 L19.06 24.10 L19.34 24.40 L19.63 24.72 L19.93 25.09 L20.23 25.50 L20.52 25.93 L20.80 26.37 L21.08 26.81 L21.35 27.26 L21.61 27.70 L21.88 28.12 L22.14 28.53 L22.39 28.91 L22.63 29.25 L22.87 29.55 L23.08 29.79 L23.29 29.99 L23.52 30.17 L23.76 30.36 L24.00 30.52 L24.24 30.66 L24.46 30.79 L24.69 30.89 L24.90 30.98 L25.11 31.05 L25.32 31.09 L25.52 31.13 L25.71 31.14 L25.91 31.14 L26.10 31.12 L26.30 31.08 L26.52 31.02 L26.78 30.93 L27.06 30.82 L27.35 30.67 L27.66 30.50 L27.97 30.30 L28.29 30.09 L28.59 29.86 L28.89 29.61 L29.17 29.36 L29.43 29.09 L29.67 28.83 L29.87 28.56 L30.05 28.29 L30.22 28.00 L30.38 27.67 L30.53 27.32 L30.68 26.94 L30.81 26.54 L30.93 26.12 L31.03 25.70 L31.12 25.26 L31.19 24.82 L31.24 24.38 L31.27 23.95 L31.29 23.53 L31.28 23.12 L31.26 22.73 L31.21 22.33 L31.13 21.90 L31.03 21.45 L30.91 20.98 L30.76 20.50 L30.60 20.02 L30.42 19.55 L30.23 19.10 L30.03 18.67 L29.82 18.27 L29.61 17.91 L29.41 17.60 L29.22 17.34 L29.05 17.16 L28.89 17.01 L28.71 16.88 L28.51 16.77 L28.29 16.67 L28.05 16.59 L27.80 16.52 L27.54 16.47 L27.28 16.45 L27.02 16.44 L26.77 16.45 L26.53 16.47 L26.31 16.52 L26.11 16.57 L25.94 16.64 L25.77 16.72 L25.58 16.84 L25.38 16.98 L25.16 17.16 L24.95 17.37 L24.73 17.60 L24.52 17.85 L24.32 18.11 L24.14 18.40 L23.97 18.69 L23.82 18.99 L23.70 19.29 L23.60 19.59 L23.52 19.89 L23.46 20.21 L23.42 20.57 L23.40 20.96 L23.39 21.39 L23.41 21.83 L23.44 22.30 L23.49 22.77 L23.56 23.26 L23.64 23.75 L23.74 24.25 L23.86 24.74 L23.98 25.22 L24.12 25.70 L24.27 26.15 L24.44 26.61 L24.64 27.08 L24.85 27.57 L25.09 28.06 L25.35 28.56 L25.62 29.06 L25.90 29.55 L26.19 30.03 L26.49 30.50 L26.80 30.96 L27.11 31.38 L27.41 31.79 L27.71 32.16 L28.00 32.50 L28.29 32.81 L28.60 33.10 L28.91 33.38 L29.23 33.65 L29.56 33.90 L29.89 34.14 L30.22 34.36 L30.55 34.55 L30.87 34.73 L31.19 34.89 L31.49 35.02 L31.78 35.13 L32.05 35.22 L32.29 35.28 L32.49 35.32 L32.68 35.33 L32.86 35.33 L33.05 35.31 L33.24 35.28 L33.43 35.23 L33.64 35.16 L33.85 35.07 L34.07 34.97 L34.29 34.86 L34.53 34.73 L34.77 34.58 L35.01 34.43 L35.24 34.29 L35.42 34.15 L35.61 33.99 L35.81 33.79 L36.03 33.55 L36.26 33.29 L36.49 33.00 L36.73 32.70 L36.97 32.39 L37.22 32.08 L37.48 31.77 L37.74 31.47 L38.02 31.18 L38.33 30.91 L38.66 30.67 L38.96 30.49 L39.26 30.34 L39.55 30.22 L39.85 30.13 L40.15 30.06 L40.44 30.02 L40.73 30.00 L41.02 30.01 L41.29 30.03 L41.55 30.07 L41.79 30.12 L42.02 30.19 L42.24 30.26 L42.49 30.34 L42.79 30.47 L43.08 30.64 L43.35 30.82 L43.61 31.01 L43.85 31.21 L44.07 31.41 L44.29 31.60 L44.49 31.80 L44.68 31.99 L44.85 32.16 L45.00 32.31 L45.13 32.44 L45.22 32.52 L45.30 32.59"/><path d="M5.10 28.78 L5.23 28.60 L5.39 28.37 L5.56 28.11 L5.74 27.83 L5.94 27.53 L6.15 27.21 L6.36 26.89 L6.59 26.56 L6.82 26.25 L7.05 25.94 L7.27 25.66 L7.49 25.41 L7.70 25.19 L7.89 25.02 L8.10 24.85 L8.32 24.67 L8.56 24.50 L8.80 24.34 L9.04 24.19 L9.29 24.05 L9.54 23.92 L9.80 23.80 L10.05 23.69 L10.30 23.59 L10.54 23.50 L10.78 23.43 L11.01 23.37 L11.23 23.33 L11.45 23.30 L11.68 23.27 L11.90 23.26 L12.13 23.26 L12.36 23.27 L12.59 23.29 L12.82 23.32 L13.05 23.36 L13.28 23.41 L13.51 23.48 L13.74 23.55 L13.97 23.63 L14.20 23.72 L14.42 23.82 L14.64 23.93 L14.85 24.05 L15.07 24.18 L15.28 24.32 L15.50 24.48 L15.72 24.65 L15.94 24.83 L16.16 25.02 L16.39 25.23 L16.62 25.46 L16.85 25.69 L17.09 25.95 L17.34 26.21 L17.57 26.48 L17.80 26.75 L18.03 27.06 L18.27 27.41 L18.52 27.80 L18.77 28.22 L19.04 28.66 L19.31 29.10 L19.59 29.56 L19.87 30.00 L20.17 30.45 L20.48 30.88 L20.80 31.29 L21.15 31.67 L21.51 32.01 L21.85 32.30 L22.19 32.55 L22.53 32.78 L22.88 33.00 L23.24 33.20 L23.61 33.37 L24.00 33.52 L24.39 33.65 L24.79 33.74 L25.20 33.81 L25.62 33.84 L26.05 33.84 L26.47 33.79 L26.90 33.72 L27.33 33.60 L27.75 33.45 L28.18 33.27 L28.60 33.06 L29.03 32.83 L29.45 32.57 L29.86 32.28 L30.27 31.98 L30.66 31.65 L31.04 31.30 L31.41 30.93 L31.75 30.54 L32.07 30.13 L32.35 29.71 L32.60 29.27 L32.83 28.81 L33.03 28.34 L33.22 27.84 L33.39 27.33 L33.54 26.81 L33.67 26.28 L33.78 25.74 L33.86 25.19 L33.93 24.65 L33.97 24.10 L33.99 23.55 L33.98 23.01 L33.94 22.47 L33.88 21.93 L33.78 21.37 L33.66 20.81 L33.51 20.24 L33.33 19.67 L33.14 19.10 L32.93 18.55 L32.70 18.00 L32.45 17.48 L32.19 16.97 L31.91 16.49 L31.61 16.04 L31.30 15.63 L30.95 15.24 L30.57 14.90 L30.16 14.61 L29.74 14.37 L29.30 14.17 L28.85 14.01 L28.39 13.89 L27.93 13.80 L27.47 13.75 L27.02 13.74 L26.57 13.75 L26.13 13.81 L25.69 13.89 L25.27 14.01 L24.86 14.16 L24.46 14.36 L24.09 14.59 L23.72 14.85 L23.37 15.14 L23.03 15.46 L22.71 15.81 L22.40 16.18 L22.11 16.57 L21.84 16.98 L21.59 17.41 L21.37 17.86 L21.17 18.33 L21.01 18.82 L20.88 19.31 L20.79 19.82 L20.73 20.34 L20.70 20.87 L20.69 21.42 L20.71 21.97 L20.75 22.53 L20.81 23.10 L20.89 23.67 L20.99 24.25 L21.10 24.82 L21.23 25.39 L21.38 25.95 L21.55 26.50 L21.73 27.05 L21.93 27.59 L22.15 28.14 L22.40 28.70 L22.67 29.26 L22.96 29.82 L23.26 30.38 L23.58 30.92 L23.90 31.46 L24.24 31.99 L24.58 32.50 L24.93 32.98 L25.28 33.45 L25.64 33.89 L26.00 34.30 L26.36 34.69 L26.75 35.07 L27.14 35.42 L27.54 35.76 L27.95 36.07 L28.36 36.37 L28.78 36.64 L29.20 36.90 L29.62 37.13 L30.04 37.33 L30.46 37.52 L30.88 37.68 L31.29 37.81 L31.71 37.92 L32.15 37.99 L32.58 38.03 L33.01 38.03 L33.42 37.98 L33.82 37.91 L34.20 37.81 L34.56 37.69 L34.91 37.55 L35.25 37.40 L35.57 37.24 L35.87 37.07 L36.17 36.89 L36.46 36.71 L36.76 36.51 L37.10 36.26 L37.44 35.97 L37.76 35.66 L38.05 35.34 L38.33 35.02 L38.59 34.69 L38.84 34.38 L39.09 34.07 L39.31 33.79 L39.53 33.53 L39.73 33.31 L39.90 33.13 L40.04 33.01 L40.14 32.93 L40.26 32.86 L40.37 32.80 L40.48 32.76 L40.56 32.73 L40.64 32.71 L40.72 32.70 L40.79 32.70 L40.87 32.70 L40.95 32.71 L41.04 32.72 L41.15 32.75 L41.27 32.78 L41.40 32.82 L41.51 32.86 L41.58 32.89 L41.67 32.94 L41.79 33.02 L41.93 33.13 L42.10 33.26 L42.26 33.41 L42.44 33.57 L42.61 33.74 L42.78 33.90 L42.94 34.06 L43.09 34.22 L43.24 34.36 L43.38 34.50 L43.50 34.61"/><path stroke-width="1.3" d="M6.2 26.2V42M9.4 23.9V42M12.6 23.3V42M15.8 24.4V42M19 27.5V42M31 37.7V42M35 37.4V42M39.4 33.2V42M42.6 33.3V42"/><path d="M3 42H45"/><g transform="translate(12.6 19.4)" stroke-width="1.6"><path d="M-5.6 -1.4V-7a1.2 1.2 0 0 1 2.4 0V-4.4H3.4a2.4 2.4 0 0 1 2.2 1.5l.4 1a.8.8 0 0 1-.7 1.1H-4.8a.8.8 0 0 1-.8-.6z"/><circle cx="-3.2" cy="0.1" r="1" fill="currentColor" stroke="none"/><circle cx="3.2" cy="0.1" r="1" fill="currentColor" stroke="none"/><circle cx="-0.6" cy="-6.6" r="1.3"/><circle cx="2.8" cy="-6.6" r="1.3"/></g></g>',
  // a stage with its curtains and a star
  show: '<path d="M6 41H42"/><path d="M8 41V10.5Q24 4.5 40 10.5V41"/><path d="M8 10.5Q10.5 22 9.5 34Q13 30 16 33Q15.5 20 13 11.6"/><path d="M40 10.5Q37.5 22 38.5 34Q35 30 32 33Q32.5 20 35 11.6"/><path d="M24 17.5l2.3 4.7 5.2.8-3.8 3.7.9 5.2-4.6-2.4-4.6 2.4.9-5.2-3.8-3.7 5.2-.8z"/><path d="M14 37H34"/>',
  // a plate with a fork and a knife
  food: '<circle cx="24" cy="25" r="11"/><circle cx="24" cy="25" r="7"/><path d="M7 8v8a3 3 0 0 0 6 0V8M10 8v8M10 19v21"/><path d="M38 40V9c-3.2 2-4.6 6.4-4.6 11.5V26H38"/>',
  // a shopping bag
  shop: '<path d="M9.5 16H38.5L41 41.5a1.5 1.5 0 0 1-1.5 1.5H8.5A1.5 1.5 0 0 1 7 41.5z"/><path d="M17 20V13a7 7 0 0 1 14 0v7"/><circle cx="17" cy="20.5" r="1.2" fill="currentColor" stroke="none"/><circle cx="31" cy="20.5" r="1.2" fill="currentColor" stroke="none"/><path d="M12 36.5H36"/>',
  // a paw print (animal trails)
  trail: '<path d="M24 23c5 0 7.500 4 9.500 7.500 2.500 4.500-.5 9.500-5 9-2-.2-3-.8-4.500-.8s-2.500.6-4.500.8c-4.500.5-7.500-4.500-5-9C16.500 27 19 23 24 23z"/><path d="M18 8.500c2.400 0 3.700 2.600 3.500 5.500s-1.500 5-3.500 5-3.700-2.400-3.700-5.200S15.800 8.500 18 8.500zM30 8.500c2.200 0 3.700 2.500 3.700 5.300S32 19 30 19s-3.300-2.100-3.500-5 1.100-5.500 3.500-5.500z"/><path d="M8.800 18.500c2.100-.6 4 1.200 4.700 3.800s0 4.700-1.800 5.200-3.900-1.300-4.600-3.800-.3-4.700 1.700-5.200zM39.200 18.500c2 .5 2.400 2.700 1.700 5.200s-2.800 4.300-4.600 3.800-2.500-2.600-1.800-5.200 2.600-4.400 4.700-3.800z"/>',
  // an open safari truck: canopy, rows of seats, big wheels
  safari: '<path d="M4 11h31M7 11v18M16 11v11M25 11v11M34 11v11"/><path d="M4 22h30l6 1.500a4 4 0 0 1 3.500 4V34H40M4 22v12h4M18 34h12"/><circle cx="13" cy="35" r="5"/><circle cx="35" cy="35" r="5"/><path d="M4 28h30"/>',
  // a small boat on two waves
  boat: '<path d="M6 25h36l-4.500 9.500a3 3 0 0 1-2.700 1.500H13.200a3 3 0 0 1-2.700-1.500z"/><path d="M14 25v-6a2 2 0 0 1 2-2h7v8M27 25v-5a2 2 0 0 1 2-2h5v7"/><path d="M4 42c3 0 3-2 6.500-2s3.500 2 7 2 3.500-2 6.500-2 3.500 2 7 2 3.500-2 6.500-2 3.500 2 6.500 2"/>',
  // ride kinds (Sergiy 2026-12-23: each ride's icon shows what kind of ride it is; the pack picks one with "icon", see parks/README.md)
  // a boat with a water cannon (interactive boat ride)
  waterboat: '<path d="M3 28h31l-4 8a3 3 0 0 1-2.700 1.700H10.200a3 3 0 0 1-2.700-1.700z"/><path d="M8 28v-5a4 4 0 0 1 8 0v5"/><circle cx="12" cy="13.500" r="3.200"/><path d="M23 28v-6l7-4M21.500 22l3.500 1"/><path d="M32.500 15.500C34 7 42.500 6 43.500 14"/><path d="M43.500 20c-1.700 2.500-2.300 3.400-2.300 4.600a2.300 2.300 0 0 0 4.600 0c0-1.200-.6-2.100-2.300-4.600z"/><path d="M4 43.500c3 0 3-2 6.500-2s3.500 2 7 2 3.500-2 6.500-2 3.500 2 7 2 3.500-2 6.500-2 3.500 2 6.500 2"/>',
  // a cup and saucer that turns
  teacup: '<path d="M10 16h24v7a11 11 0 0 1-11 11h-2A11 11 0 0 1 10 23z"/><path d="M34 19h3a4 4 0 0 1 0 9h-4.500"/><path d="M5 38q17 6 34 0"/><path d="M14 10a11 4 0 0 1 16-1M30 5v4.500h-4.500"/>',
  // an old house with a tower, bare windows and a crescent moon
  manor: '<path d="M8 42V24l9-7 9 7v18M26 42V18h12v24M24 18l8-10 8 10"/><path d="M4 42h40"/><path d="M14 42v-7a3 3 0 0 1 6 0v7M17 24v4M32 22v5M32 32v4"/><path d="M12 5a5 5 0 1 0 4 8a5 5 0 0 1-4-8"/>',
  // a rider leaning over a two-wheeled light cycle on its track
  bike: '<circle cx="11" cy="31" r="6.500"/><circle cx="37" cy="31" r="6.500"/><path d="M11 24.500q10-8 26 0M17 31h14"/><circle cx="33" cy="12" r="3.500"/><path d="M29 15 17 20l5 4M29 16l3 6"/><path d="M4 42h40M8 9h10M4 14h9"/>',
  // a flying carpet with tassels
  carpet: '<path d="M6 25q9-8 18 0t18 0l-4 9q-7 6-15 0t-15 0z"/><path d="M6 25l-3 3M42 25l3-3M10 34l-3 3M38 34l3 3"/><circle cx="24" cy="12" r="4"/><path d="M18 24a6 6 0 0 1 12 1"/><path d="M6 43h9M31 43h9"/>',
  // a tree house: crown, trunk, a hut on a platform and a ladder
  treehouse: '<path d="M14 20a8 8 0 0 1 3-13a9 9 0 0 1 15 1a7 7 0 0 1 3 12"/><path d="M16 28v-8l8-6 8 6v8M12 28h24"/><path d="M21 28l-2 15M27 28l2 15M14 43h20"/><path d="M36 28v15M41 28v15M36 33h5M36 38h5M24 28v-5"/>',
  // a storybook castle: two towers, a taller one between them, a gate
  castle: '<path d="M6 42V22h9v20M33 42V22h9v20M15 28h18"/><path d="M6 22l4.500-9 4.500 9M33 22l4.500-9 4.500 9"/><path d="M19 28V15h10v13M19 15l5-11 5 11"/><path d="M20 42v-5a4 4 0 0 1 8 0v5M4 42h40"/>',
  // two joined notes
  music: '<circle cx="13.500" cy="36" r="5.500"/><circle cx="34.500" cy="31" r="5.500"/><path d="M19 36V11l21-5v26M19 18l21-5"/>',
  // a sailing ship over the clouds
  sail: '<path d="M9 27h30l-5 8H15z"/><path d="M24 27V6M24 8l11 13H24M22 12l-9 10h9"/><path d="M5 41a4 4 0 0 1 7-2a5 5 0 0 1 9 0M27 41a5 5 0 0 1 9 0a4 4 0 0 1 7 1"/>',
  // two bursts of fireworks
  firework: '<path d="M19 6v6M19 24v6M7 18h6M25 18h6M10.500 9.500l4 4M23.500 22.500l4 4M27.500 9.500l-4 4M14.500 22.500l-4 4"/><path d="M37 24v4M37 34v4M30 31h4M40 31h4"/><path d="M19 34v9M37 41v3"/>',
  // a parade float: flags, a star and wheels
  parade: '<path d="M6 34V24h12l4-8h20v18z"/><path d="M32 20l1.500 3.200 3.500.4-2.600 2.400.7 3.500-3.100-1.700-3.100 1.700.7-3.500-2.600-2.400 3.500-.4z"/><circle cx="14" cy="38" r="4"/><circle cx="34" cy="38" r="4"/><path d="M12 24V8l7 3-7 3M27 16V6l6 2.500-6 2.500"/>',
  // a big wheel: rim, spokes, cabins, two legs
  ferris: '<circle cx="24" cy="20" r="11"/><circle cx="24" cy="20" r="3"/><path d="M27.0 20.0L35.0 20.0M26.1 22.1L31.8 27.8M24.0 23.0L24.0 31.0M21.9 22.1L16.2 27.8M21.0 20.0L13.0 20.0M21.9 17.9L16.2 12.2M24.0 17.0L24.0 9.0M26.1 17.9L31.8 12.2"/><circle cx="37.4" cy="20.0" r="2.4"/><circle cx="33.5" cy="29.5" r="2.4"/><circle cx="24.0" cy="33.4" r="2.4"/><circle cx="14.5" cy="29.5" r="2.4"/><circle cx="10.6" cy="20.0" r="2.4"/><circle cx="14.5" cy="10.5" r="2.4"/><circle cx="24.0" cy="6.6" r="2.4"/><circle cx="33.5" cy="10.5" r="2.4"/><path d="M22 23 15 44M26 23l7 21M9 44h30"/>',
  // a carousel: scalloped canopy, poles, two seats, the platform
  carousel: '<path d="M24 4v3M24 7 6 17h36z"/><path d="M6 17v2a3 3 0 0 0 6 0a3 3 0 0 0 6 0a3 3 0 0 0 6 0a3 3 0 0 0 6 0a3 3 0 0 0 6 0a3 3 0 0 0 6 0v-2"/><path d="M24 23v16M13 23v16M35 23v16"/><path d="M8.500 29q4.500 4 9 0M30.500 32q4.500 4 9 0"/><path d="M5 39h38M9 43h30"/>',
  // a little coaster car on a stretched spring, over low humps
  slinkycoaster: '<path d="M4 41c5 0 6-9 11-9s6 9 11 9 6-9 11-9 4 3 7 5"/><path d="M4 45h40"/><path d="M6 27v-7a3 3 0 0 1 3-3h3v10zM42 27v-7a3 3 0 0 0-3-3h-3v10z"/><path d="M12 24.500c0-9 4-9 4 0s4 9 4 0 4-9 4 0 4 9 4 0 4-9 4 0 4 9 4 0"/><circle cx="9" cy="10.500" r="3"/><circle cx="39" cy="10.500" r="3"/>',
  // two small saucers swinging round on a turning plate
  saucer: '<path d="M4 23c0-3 4-5 9.500-5S23 20 23 23s-4 5-9.500 5S4 26 4 23zM25 31c0-3 4-5 9.500-5s9.500 2 9.500 5-4 5-9.500 5-9.500-2-9.500-5z"/><path d="M8.500 18.500a5 6 0 0 1 10 0M29.500 26.500a5 6 0 0 1 10 0"/><path d="M27 8.500c7-1.500 13 1.500 15.500 7.500M44 10.500l-1 6-5.500-2M21 42c-7 1.500-13-1-15.500-6.500M4 41l1-6 5.500 2"/>',
  // a target and a toy cannon (shooting ride)
  shooter: '<circle cx="31" cy="16" r="12"/><circle cx="31" cy="16" r="7"/><circle cx="31" cy="16" r="2"/><path d="M4 40l3-9 13-6 4 8-13 6z"/><path d="M19 29l5-2.500M9 39l2 5h6l-1-7"/>',
  // a small steam engine with a puff of smoke
  engine: '<path d="M5 35V22h21v-9h15v22"/><path d="M23 9.500h21M30 17.500h7v7h-7zM9 22v-6M6.500 16h7M13.500 16v6"/><path d="M4 35h40"/><circle cx="12" cy="38.500" r="3.500"/><circle cx="22" cy="38.500" r="3.500"/><circle cx="35" cy="37" r="5"/><path d="M8 11.500a3 3 0 0 1 1-5.500 4 4 0 0 1 7.500-1 3.200 3.200 0 0 1 1 6"/>',
  // an open ride pod seen from the front, free of rails
  rover: '<path d="M8 30l3-11a3 3 0 0 1 3-2h20a3 3 0 0 1 3 2l3 11v6a2 2 0 0 1-2 2H10a2 2 0 0 1-2-2z"/><path d="M8 30h32M12 34h5M31 34h5"/><circle cx="18" cy="10" r="3.500"/><circle cx="30" cy="10" r="3.500"/><path d="M15.500 24h17"/><path d="M4 43.500c4-2.500 6 2.500 10 0s6 2.500 10 0 6 2.500 10 0 6 2.500 10 0"/>',
  // a round cockpit window with two pilots' seats
  cockpit: '<circle cx="24" cy="18" r="14"/><circle cx="24" cy="18" r="5"/><path d="M24 4v9M24 23v9M10 18h9M29 18h9M14.100 8.100l6.400 6.400M27.500 21.500l6.400 6.400M33.900 8.100l-6.400 6.400M20.500 21.500l-6.400 6.400"/><path d="M8 44v-7a3 3 0 0 1 3-3h5a3 3 0 0 1 3 3v7M29 44v-7a3 3 0 0 1 3-3h5a3 3 0 0 1 3 3v7M4 44h40"/>',
  // a lift car dropping down its shaft
  droptower: '<path d="M10 44V6h28v38M6 44h36M10 6l14-3.500L38 6"/><rect x="15" y="16" width="18" height="15" rx="1.500"/><path d="M24 16v15M24 5v11"/><path d="M20 35.500l4 4.500 4-4.500"/><path d="M18.500 11l0-1M29.500 11l0-1"/>',
  // a vertical loop with a car and a music note
  loopcoaster: '<path d="M3 42h13c9 0 17-6 17-16a11 11 0 0 0-22 0c0 10 8 16 17 16h17"/><path d="M8 44.500h8M32 44.500h8"/><path d="M17 11.500l7-3 3 4.500-7 3z"/><path d="M38 17V6l6-1.500v10"/><circle cx="36" cy="17" r="2"/><circle cx="42" cy="14.500" r="2"/>',
  // a pencil drawing a curve (drawing class, animation)
  pencil: '<path d="M30 7l9 9-20 20-11 3 3-12z"/><path d="M26 11l9 9M11 27l8 9"/><path d="M8 39l3-1"/><path d="M22 43c4-3 7-3 10-1s7 1 11-2"/>',
  // a framed picture (exhibits)
  exhibit: '<path d="M24 4l-9 8M24 4l9 8"/><rect x="6" y="12" width="36" height="28" rx="2"/><rect x="11" y="17" width="26" height="18"/><path d="M11 32l8-8 6 6 4-4 8 7"/><circle cx="29.500" cy="21.500" r="2"/>',
  // a film clapper
  film: '<rect x="6" y="20" width="36" height="22" rx="2"/><path d="M6 20l-1-6 35-7 1.500 6.500z"/><path d="M13 12.500l5 5M22 10.500l5 5M31 8.800l5 5"/><path d="M20 26l9 5-9 5z"/>',
  // a mine cart on a sloping rail
  minecart: '<path d="M9 20h30l-4 12.500H13z"/><path d="M6.500 20h35M11 26h26"/><circle cx="17.500" cy="9.500" r="3.200"/><circle cx="30.500" cy="9.500" r="3.200"/><path d="M12.500 20v-1a5 4 0 0 1 10 0v1M25.500 20v-1a5 4 0 0 1 10 0v1"/><circle cx="17.500" cy="36.200" r="3.300"/><circle cx="30.500" cy="36.200" r="3.300"/><path d="M4 40h40M10 40v4M24 40v4M38 40v4"/>',
  // a kart from the side: driver, wheel, big tyres
  kart: '<path d="M4 31v-6h8l3-7M18 31h11M41 31h3v-3l-9-5h-9l-3 4h-8"/><path d="M29 23l-3-5"/><circle cx="19" cy="12" r="4.500"/><circle cx="12" cy="33" r="5.500"/><circle cx="35" cy="33" r="5.500"/><path d="M19 17l1.500 5h5"/>',
  // a round car on a raised track (slow tour, never stops)
  tour: '<path d="M9 18h30v5a8 8 0 0 1-8 8H17a8 8 0 0 1-8-8z"/><circle cx="18" cy="10" r="3.500"/><circle cx="30" cy="10" r="3.500"/><path d="M13 18a5 4 0 0 1 10 0M25 18a5 4 0 0 1 10 0"/><path d="M4 35h40M4 39h40M13 39v5M35 39v5"/>',
  // a robot arm carrying a row of seats
  robotarm: '<path d="M4 43h16M7 43l2-7h6l2 7"/><path d="M12 32.500V17M14.500 13 25 9"/><circle cx="12" cy="14" r="3.500"/><path d="M34 13V9h-9M23.500 14h21"/><circle cx="29" cy="20" r="2.800"/><circle cx="39" cy="20" r="2.800"/><path d="M24.500 32v-3a4.500 4 0 0 1 9 0v3M34.500 32v-3a4.500 4 0 0 1 9 0v3M23 32h22"/><path d="M26 37a14 6 0 0 0 16 0"/>',
  // a cabin that moves every way
  cabin: '<rect x="12" y="12" width="24" height="24" rx="3"/><circle cx="19" cy="21" r="2.600"/><circle cx="29" cy="21" r="2.600"/><path d="M14.500 36v-5a4.500 4 0 0 1 9 0v5M24.500 36v-5a4.500 4 0 0 1 9 0v5"/><path d="M20.500 5.500 24 2l3.500 3.500M20.500 42.500 24 46l3.500-3.500M5.500 20.500 2 24l3.500 3.500M42.500 20.500 46 24l-3.500 3.500"/>',
  // a coaster car that turns on its track
  spincoaster: '<path d="M13 25h22l-2.500 7h-17z"/><path d="M15 25v-4a4 4 0 0 1 8 0v4M25 25v-4a4 4 0 0 1 8 0v4"/><path d="M4 40q20-6 40 0M4 44.500q20-6 40 0"/><path d="M40 21C40 11 33 5.500 24 5.500S8 11 8 20"/><path d="M4.500 16.500 8 21l4.500-3.500"/>',
  // a rocket on its way up (space flight simulator)
  rocket: '<path d="M24 3c6 5 8.500 11 8.500 18v9h-17v-9C15.500 14 18 8 24 3z"/><circle cx="24" cy="17.500" r="3.800"/><path d="M15.500 20 9 27.500V36l6.500-4M32.500 20 39 27.500V36l-6.500-4"/><path d="M18 30v4h12v-4"/><path d="M20 38.500v3M24 38.500V45M28 38.500v3"/>',
  // water park kinds: a tower with a slide winding down into the water
  waterslide: '<path d="M7 7h11v5H7zM9.500 12v26M15.500 12v26M9.500 21h6M9.500 30h6"/><path d="M18 8.500h12a8 8 0 0 1 0 16h-3a5.500 5.500 0 0 0 0 11h15"/><path d="M18 13h12a3.500 3.500 0 0 1 0 7h-3a10 10 0 0 0-7 17"/><path d="M4 43.500c3 0 3-2 6.500-2s3.500 2 7 2 3.500-2 6.500-2 3.500 2 7 2 3.500-2 6.500-2 3.500 2 6.500 2"/>',
  // a steep body slide: a capsule at the top and the drop into the pool
  bodydrop: '<path d="M8 6a5 5 0 0 1 10 0v7H8z"/><path d="M8 13c0 16 6 24 34 24M18 13c0 10 6 17 24 17"/><circle cx="17.500" cy="22" r="2.300"/><path d="M19 25l5 5"/><path d="M4 43.500c3 0 3-2 6.500-2s3.500 2 7 2 3.500-2 6.500-2 3.500 2 7 2 3.500-2 6.500-2 3.500 2 6.500 2"/>',
  // a round raft with riders on a wave
  raftslide: '<path d="M7 27a17 7 0 0 0 34 0a17 7 0 0 0-34 0z"/><path d="M12 25.500a12 3.500 0 0 1 24 0"/><circle cx="17" cy="15.500" r="3"/><circle cx="31" cy="15.500" r="3"/><circle cx="24" cy="12.500" r="3"/><path d="M13 23c0-3 1.500-4.500 4-4.500M35 23c0-3-1.500-4.500-4-4.500M20 21.500c0-4 1.500-5.500 4-5.500s4 1.500 4 5.500"/><path d="M9 32c3 6 27 6 30 0"/><path d="M4 43.500c3 0 3-2 6.500-2s3.500 2 7 2 3.500-2 6.500-2 3.500 2 7 2 3.500-2 6.500-2 3.500 2 6.500 2"/>',
  // a floating ring on calm water (a lazy river)
  tubering: '<path d="M6 26a18 8 0 0 0 36 0a18 8 0 0 0-36 0z"/><path d="M16 25a8 3 0 0 0 16 0a8 3 0 0 0-16 0z"/><path d="M12 20l5 3M36 20l-5 3M24 34v-6"/><path d="M33 7a4.500 4.500 0 1 0 5 7"/><path d="M4 43.500c3 0 3-2 6.500-2s3.500 2 7 2 3.500-2 6.500-2 3.500 2 7 2 3.500-2 6.500-2 3.500 2 6.500 2"/>',
  // a curling wave
  wave: '<path d="M4 36c8 0 11-6 13-13 2-8 8-13 16-13 6 0 10 4 10 9 0 4-3 7-6.500 7-3 0-5-2-5-4.500"/><path d="M31.500 21.500c-5 1-7 5-6 9 1 3.500 4 5.500 8 5.500h10"/><path d="M11 24c1-2 2-4 3.500-6"/><path d="M4 43.500c3 0 3-2 6.500-2s3.500 2 7 2 3.500-2 6.500-2 3.500 2 7 2 3.500-2 6.500-2 3.500 2 6.500 2"/>',
  // a long raft going over a hump of its channel
  canoe: '<path d="M3 38c10 0 12-16 21-16s11 16 21 16"/><path d="M10 17c8-6 20-6 28 0l-3.500 5c-6-4-15-4-21 0z"/><circle cx="18" cy="8.500" r="2.600"/><circle cx="29" cy="8.500" r="2.600"/><path d="M4 43.500c3 0 3-2 6.500-2s3.500 2 7 2 3.500-2 6.500-2 3.500 2 7 2 3.500-2 6.500-2 3.500 2 6.500 2"/>',
  // a bench hanging from a cable, with two riders (ski lift)
  chairlift: '<path d="M4 13 44 5M24 9v9M10 41V24a6 6 0 0 1 6-6h16a6 6 0 0 1 6 6v17M10 36h28M10 41h28"/><circle cx="18.500" cy="25.500" r="2.800"/><circle cx="29.500" cy="25.500" r="2.800"/><path d="M14.500 36v-1.500a4 4 0 0 1 8 0V36M25.500 36v-1.500a4 4 0 0 1 8 0V36"/>',
  // a fountain with three jets over a basin (water walk)
  fountain: '<path d="M24 32V9M24 13c-5-6-12-3.500-12.500 5M24 13c5-6 12-3.500 12.500 5M24 20c-3-3.500-7-2-7.200 3M24 20c3-3.500 7-2 7.200 3"/><path d="M6 32h36l-4 7.500a3 3 0 0 1-2.600 1.500H12.600A3 3 0 0 1 10 39.500z"/><path d="M17 41l-1 4h16l-1-4"/><path d="M11.500 22v3M36.500 22v3"/>',
  // a winged coaster car on its track
  glider: '<path d="M10 23h26l6 4-4 5H14z"/><path d="M28 23 6 6c13-2 25 4 30 17M15 13c5 0 10 3 13 10"/><circle cx="38" cy="16" r="3.300"/><path d="M3 41q21-6 42-3M8 40v5M24 37.500V45M40 37.500V45"/>',
  // a swinging arm on a tower, with a winged seat at its end
  skyarm: '<path d="M13 45 22 27l9 18M9 45h26M17 37h10"/><circle cx="22" cy="24" r="3.200"/><path d="M24.500 21.500 33 13.500M19.500 26.500 15 31"/><circle cx="36" cy="11" r="3.500"/><path d="M33 8 23 5l7 9zM39 14l4 9.500-9-6z"/><path d="M8 26A15 15 0 0 1 17 11M12.500 10l5 .7-1.700 4.800"/>',
  // a winged mount with a rider, over the clouds (flight simulator)
  flight: '<path d="M3 11c9-2 16 2 21 11 5-9 12-13 21-11-3.500 2-5 5-5.500 8.500-6-1-10.500 2-12.500 7.500l-3 7-3-7c-2-5.500-6.500-8.500-12.500-7.500C8 16 6.500 13 3 11z"/><path d="M22 18l2-4.500 2 4.500"/><path d="M4 43h11a3.700 3.700 0 0 0 .3-7.400 5.500 5.500 0 0 0-9.800-.8M44 43H33a3.700 3.700 0 0 1-.3-7.400 5.500 5.500 0 0 1 9.800-.8"/>',
  // a coaster car climbing a mountain
  mountain: '<path d="M19 18 28 4l6 9 3-3 8.500 17"/><path d="M23.500 11l4 3 3-2.500 3.500 2"/><path d="M3 28.500c6-3.500 14-3.500 20 1.500s12 7 22 6"/><path d="M9 26.700V44M20 28.500V44M31 34.800V44M41 36.500V44M3 44h42"/><path d="M5 16.500h9l4 5v2.500H5z"/>',
  // a train from the front on its rails
  train: '<path d="M13 9h22a4 4 0 0 1 4 4v18a5 5 0 0 1-5 5H14a5 5 0 0 1-5-5V13a4 4 0 0 1 4-4z"/><path d="M9 25h30M24 14v11M13.500 14h21"/><circle cx="16" cy="30.500" r="1.800"/><circle cx="32" cy="30.500" r="1.800"/><path d="M16 36l-5 7M32 36l5 7M13.500 40h21M20 5h8"/>',
  // a smile (character greetings)
  meet: '<circle cx="24" cy="24" r="18"/><path d="M15.500 27.500c2 5 5 7.300 8.500 7.300s6.500-2.300 8.500-7.300"/><path d="M17.500 17.500v3M30.500 17.500v3"/>',
  // a ticket with two arrows (line-skip pass)
  pass: '<path d="M6 13h36v6.700a4.300 4.300 0 0 0 0 8.600V35H6v-6.700a4.300 4.300 0 0 0 0-8.600z"/><path d="M17 18l6 6-6 6M26 18l6 6-6 6"/>',
  // a map pin on the ground
  place: '<path d="M24 41c-6.5-8-12-14.6-12-21.6a12 12 0 0 1 24 0C36 26.4 30.5 33 24 41z"/><circle cx="24" cy="19.5" r="4.6"/><path d="M14 38.5c-4.3.8-7 2-7 3.3 0 2.3 7.6 4.2 17 4.2s17-1.9 17-4.2c0-1.3-2.7-2.5-7-3.3"/>',
  // a park ticket with a star and a tear line
  start: '<path d="M6 14h36v6.2a3.8 3.8 0 0 0 0 7.6V34H6v-6.2a3.8 3.8 0 0 0 0-7.6z"/><path stroke-dasharray="2 3" d="M31 16.5v15"/><path d="M18.5 17.8l1.7 3.4 3.8.6-2.7 2.7.6 3.8-3.4-1.8-3.4 1.8.6-3.8-2.7-2.7 3.8-.6z"/>',
  // a locker bank with a padlock
  lockers: '<rect x="8" y="6" width="32" height="36" rx="3"/><path d="M24 6v36M8 42v2.5M40 42v2.5"/><path d="M13 11h6M13 14h6M29 11h6M29 14h6"/><path d="M20 24v5M28 24v5"/><rect x="12.5" y="33" width="7" height="4.5" rx="1"/><path d="M14 33v-1.5a2 2 0 0 1 4 0V33"/>',
  // a first aid case
  aid: '<rect x="5" y="13" width="38" height="27" rx="4"/><path d="M17 13V9.5A2.5 2.5 0 0 1 19.5 7h9A2.5 2.5 0 0 1 31 9.5V13"/><path d="M21 20h6v4.5h4.5v6H27V35h-6v-4.5h-4.5v-6H21z"/>',
  // a slide with its ladder
  play: '<path d="M8 42V12M15 42V12M8 18h7M8 25h7M8 32h7M8 12h7"/><path d="M15 12c5 0 7.5 3.4 10 9.5s6 13.5 14 13.5h3"/><path d="M15 18.8c3.4 0 5 2.4 7 7.6 2.6 6.8 6.8 14.6 17 14.6h3"/><path d="M4 42H44"/>',
  // an arch between two pillars
  gate: '<path d="M3 42H45"/><path d="M7 42V18M13 42V18M35 42V18M41 42V18"/><path d="M5 18H15M33 18H43"/><path d="M13 42V27a11 11 0 0 1 22 0v15"/><path d="M8 14h4l-2-5zM36 14h4l-2-5z"/><path d="M13 22c3.5-8 18.5-8 22 0"/><path d="M24 12v3"/>',
  // a flag on a pole
  landmark: '<path d="M14 44V5"/><path d="M14 7c5-3 9 3 14 0s9-3 12-1v15c-3-2-7-2-12 1s-9-3-14 0"/><path d="M6 44c2-4 5-6 8-6s6 2 8 6z"/>',
  // a gondola on its cable
  // a monorail from the front, astride its beam
  monorail: '<path d="M17 5h14a7 7 0 0 1 7 7.500l-1.500 15.500a4 4 0 0 1-4 3.500H15.500a4 4 0 0 1-4-3.500L10 12.500A7 7 0 0 1 17 5z"/><path d="M14.500 11.500h19l-.8 8.500H15.300zM24 11.500V20"/><circle cx="16.800" cy="25.800" r="1.500"/><circle cx="31.200" cy="25.800" r="1.500"/><path d="M19 31.500v4.500h-3M29 31.500v4.500h3M20.500 36h7v8h-7zM5 44h38"/>',
  cablecar: '<path d="M3 9.5 45 5.500M24 7.500v8"/><path d="M17.500 15.500h13a4 4 0 0 1 4 3.600L36 36a4 4 0 0 1-4 4.500H16a4 4 0 0 1-4-4.500l1.500-16.900a4 4 0 0 1 4-3.600z"/><path d="M13 29.500h22M24 20v9.500M17 20h14M19 40.500V44h10v-3.500"/>',
  // a bus from the front
  bus: '<path d="M12 6h24a4 4 0 0 1 4 4v26a2 2 0 0 1-2 2H10a2 2 0 0 1-2-2V10a4 4 0 0 1 4-4z"/><path d="M8 27h32M13 15h22v12H13zM19 10.500h10M8 16H4.500v6M40 16h3.500v6"/><circle cx="14" cy="32.500" r="1.800"/><circle cx="34" cy="32.500" r="1.800"/><path d="M12 38v4.500h5V38M31 38v4.500h5V38"/>',
  // from one park gate to the next
  hop: '<path d="M4 41V27a7 7 0 0 1 14 0v14M30 41V27a7 7 0 0 1 14 0v14M2 41h18M28 41h18"/><path d="M12 14C16 6.500 31 6 36 13"/><path d="M37 6.500V14h-7.500"/>',
  // a parking sign
  parking: '<rect x="8" y="4" width="32" height="30" rx="5"/><path d="M24 34v10M18 44h12"/><path d="M19 27V11h6.5a5 5 0 0 1 0 10H19"/>',
  // a car from the side
  car: '<path d="M5 31v-5.5c0-1.4.9-2.6 2.2-3l5-1.5 4.6-6.6a3 3 0 0 1 2.5-1.4h10.2a3 3 0 0 1 2.4 1.2l5.1 6.8 3.7 1.4A3 3 0 0 1 43 24.2V31a1 1 0 0 1-1 1h-3"/><path d="M9 32H5.6M30.5 32H17.5"/><circle cx="13" cy="32" r="4"/><circle cx="35" cy="32" r="4"/><path d="M15.2 21h18.6M24.5 15v6"/>',
  // two figures and a divider
  restroom: '<circle cx="14" cy="9.5" r="3.2"/><path d="M10 17h8v12h-2.2v12h-3.6V29H10z"/><circle cx="34" cy="9.5" r="3.2"/><path d="M30.8 17h6.4l3.6 14h-3.6V41h-6.4V31H27.2z"/><path d="M24 6v36"/>',
  // your heading arrow
  marker: '<circle cx="24" cy="24" r="19"/><path d="M24 11 33 35 24 30 15 35z"/>',
  // camera corners around a walking arrow
  ar: '<path d="M6 15V8a2 2 0 0 1 2-2h7M33 6h7a2 2 0 0 1 2 2v7M42 33v7a2 2 0 0 1-2 2h-7M15 42H8a2 2 0 0 1-2-2v-7"/><path d="M12 30h24"/><path d="M24 34V18M18.5 23 24 17.5l5.5 5.5"/><path d="M17 37c4-1.6 10-1.6 14 0"/>',
  // a ringing bell
  bell: '<path d="M12 33V21a12 12 0 0 1 24 0v12l3.5 4h-31z"/><path d="M20 41a4 4 0 0 0 8 0"/><path d="M24 5v4"/><path d="M5.5 14a17 17 0 0 1 5-8M42.5 14a17 17 0 0 0-5-8"/>',
  // three linked dots
  share: '<circle cx="12" cy="24" r="5"/><circle cx="36" cy="11" r="5"/><circle cx="36" cy="37" r="5"/><path d="M16.5 21.6l15-8.2M16.5 26.4l15 8.2"/>',
  // an i in a circle
  info: '<circle cx="24" cy="24" r="19"/><path d="M24 21v13M20.5 34h7M20.5 21H24"/><circle cx="24" cy="14.5" r="2" fill="currentColor" stroke="none"/>',
  // a phone
  phone: '<rect x="13" y="4" width="22" height="40" rx="4"/><path d="M13 11h22M13 36h22M21 7.5h6"/><circle cx="24" cy="40" r="1.4" fill="currentColor" stroke="none"/>',
  // a calendar with a tick
  cal: '<rect x="6" y="9" width="36" height="33" rx="4"/><path d="M6 18h36M15 5v8M33 5v8"/><path d="M13 25h3M22.5 25h3M32 25h3M13 32h3M22.5 32h3"/><path d="M30 34.5l3 3 5.5-6"/>',
  // a walking figure
  // a stroller: hood, seat, handle and two wheels (paths only, so the map canvas can draw it)
  stroller: '<path d="M10 22a14 14 0 0 1 14-14v14z"/><path d="M10 22h26l-3.5 9.5a3 3 0 0 1-2.8 2H17a3 3 0 0 1-2.8-2z"/><path d="M36 22l3.5-9H44"/><path d="M14.5 39.5m-3.5 0a3.5 3.5 0 1 0 7 0a3.5 3.5 0 1 0-7 0M33.5 39.5m-3.5 0a3.5 3.5 0 1 0 7 0a3.5 3.5 0 1 0-7 0"/>',
  // a service bell on a counter (guest services, concierge)
  service: '<path d="M6 37H42"/><path d="M10 37a14 14 0 0 1 28 0"/><path d="M24 23v-5M20 18h8"/><path d="M16.5 31a8 8 0 0 1 5-5"/>',
  walk: '<circle cx="26" cy="8" r="3.6"/><path d="M24 15.5l-4.5 14 7 6V44M19.5 29.5 15 44M24 15.5l-7 3.5-2.5 8M24.5 16l4.5 7 6 2.5"/>'
};
// place kinds (map Search, Add a stop) and stop kinds share one icon each
const KIND = { Ride: 'ride', Show: 'show', Food: 'food', Shop: 'shop', Restroom: 'restroom', Parking: 'parking', Car: 'car', Lockers: 'lockers', 'First aid': 'aid', 'Play area': 'play', Gateway: 'gate', Landmark: 'landmark' };
const art = n => P[n] || P[KIND[n]] || P.landmark;
const inner = n => `<g transform="scale(${24 / GRID})">${art(n)}</g>`;
const svg = (n, size, sw) => `<svg width="${size || 22}" height="${size || 22}" viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="${sw || 2}" stroke-linecap="round" stroke-linejoin="round">${inner(n)}</g></svg>`;
return { GRID, NAMES: Object.keys(P), KIND, art, inner, svg, has: n => !!(P[n] || KIND[n]) };
})();
if (typeof module !== 'undefined') module.exports = PARKICON;
