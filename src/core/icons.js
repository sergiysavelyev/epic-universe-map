/* Parkloop's own icon set: drawn for this app (no third-party icon packs; Sergiy 2026-12-16).
 * 24 x 24 grid, 2 px round strokes in currentColor, so one set reads the same on the stop strip, the map Search,
 * My day and Home. No DOM: PARKICON.svg(name, size) returns markup; PARKICON.inner(name) returns just the shapes.
 * Same file for the web app and the mobile apps.
 */
const PARKICON = (() => {
const P = {
  // a coaster: one smooth wave, low at both ends, with a small car just over the top
  ride: '<path d="M1.5 20C8.3 20 5.2 10.5 12 10.5S15.7 20 22.5 20"/><g transform="translate(13.80 10.78) rotate(19.4)" fill="currentColor" stroke="none"><rect x="-3.7" y="-5.90" width="7.4" height="3.4" rx="1.1"/><circle cx="-2.3000000000000003" cy="-2.00" r="1"/><circle cx="2.3000000000000003" cy="-2.00" r="1"/></g>',
  // a show: a star with two sparkles
  show: '<path d="M11 3.8 13.3 9.4l6 .4-4.6 3.9 1.5 5.9L11 16.4l-5.2 3.2 1.5-5.9-4.6-3.9 6-.4z"/><path d="M20 2.5v3M18.5 4h3"/>',
  // fork and knife
  food: '<path d="M5 3v5a3 3 0 0 0 6 0V3M8 3v5M8 11v10M18 21V3c-2.4 1.2-3.5 4-3.5 7.5V14H18"/>',
  // a shopping bag
  shop: '<path d="M5 8h14l-1.2 12.2a1 1 0 0 1-1 .8H7.2a1 1 0 0 1-1-.8z"/><path d="M9 11V6.5a3 3 0 0 1 6 0V11"/>',
  // a map pin
  place: '<path d="M12 21.5s-7-6.3-7-11.8a7 7 0 0 1 14 0c0 5.5-7 11.8-7 11.8z"/><circle cx="12" cy="9.7" r="2.4"/>',
  // a park ticket with a tear line
  start: '<path d="M3 6.5h18V10a2 2 0 0 0 0 4v3.5H3V14a2 2 0 0 0 0-4z"/><path d="M15 8v1.5M15 11.25v1.5M15 14.5V16"/>',
  lockers: '<rect x="5" y="10" width="14" height="11" rx="2.5"/><path d="M8 10V7.5a4 4 0 0 1 8 0V10M12 14.5v2.5"/>',
  aid: '<rect x="3" y="3" width="18" height="18" rx="5"/><path d="M12 7.5v9M7.5 12h9"/>',
  // a slide with its ladder
  play: '<path d="M4 21V5M8 21V5M4 9h4M4 13h4M4 17h4M8 5c5 0 7 9 12 16"/>',
  // an arch
  gate: '<path d="M2 21h20M4 21V10a8 8 0 0 1 16 0v11M8.5 21v-8a3.5 3.5 0 0 1 7 0v8"/>',
  // a flag on a pole
  landmark: '<path d="M5 22V3M5 4h12l-2.5 4.5L17 13H5"/>',
  parking: '<rect x="3" y="3" width="18" height="18" rx="5"/><path d="M9.5 17V7h3.5a3 3 0 0 1 0 6H9.5"/>',
  car: '<path d="M3.5 16.5v-4l2.3-5a1 1 0 0 1 .9-.6h10.6a1 1 0 0 1 .9.6l2.3 5v4z"/><path d="M3.5 12.5h17M5 16.5V19M19 16.5V19M7.5 14.5h.01M16.5 14.5h.01"/>',
  // two figures, filled (the map's own restroom glyph)
  restroom: '<circle cx="7.5" cy="4.5" r="1.9" fill="currentColor" stroke="none"/><circle cx="16.5" cy="4.5" r="1.9" fill="currentColor" stroke="none"/><path d="M5.5 8h4v6h-1v7h-2v-7h-1z" fill="currentColor" stroke="none"/><path d="M16.5 8c1.3 0 2 .6 2.3 1.6L20.5 15h-2v6h-4v-6h-2l1.7-5.4C14.5 8.6 15.2 8 16.5 8z" fill="currentColor" stroke="none"/><path d="M12 7v14" stroke-width="1" opacity=".5"/>',
  // your marker: a heading arrow
  marker: '<path d="M12 3 19.5 20 12 16l-7.5 4z"/>',
  // AR: camera corners around a walking arrow
  ar: '<path d="M4 8.5V5a1 1 0 0 1 1-1h3.5M15.5 4H19a1 1 0 0 1 1 1v3.5M20 15.5V19a1 1 0 0 1-1 1h-3.5M8.5 20H5a1 1 0 0 1-1-1v-3.5"/><path d="M12 16.5v-8M8.8 11.5 12 8.3l3.2 3.2"/>',
  bell: '<path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.8 1.5H4.2z"/><path d="M10 21h4"/>',
  share: '<circle cx="6" cy="12" r="2.6"/><circle cx="18" cy="5.5" r="2.6"/><circle cx="18" cy="18.5" r="2.6"/><path d="M8.3 10.8l7.4-4M8.3 13.2l7.4 4"/>',
  info: '<circle cx="12" cy="12" r="9.5"/><path d="M12 11v6"/><circle cx="12" cy="7.6" r="1.1" fill="currentColor" stroke="none"/>',
  phone: '<rect x="6.5" y="2.5" width="11" height="19" rx="2.5"/><path d="M10.5 18.5h3"/>',
  cal: '<rect x="3.5" y="5" width="17" height="15.5" rx="3"/><path d="M3.5 10h17M8 3v4M16 3v4M9 15l2 2 4-4"/>',
  walk: '<circle cx="13" cy="4" r="2" fill="currentColor" stroke="none"/><path d="M10 21l2-6 3 3v3M8 12l2-4h4l2 4 2 1M12 8l-1 7"/>'
};
// place kinds (map Search, Add a stop) and stop kinds share one icon each
const KIND = { Ride: 'ride', Show: 'show', Food: 'food', Shop: 'shop', Restroom: 'restroom', Parking: 'parking', Car: 'car', Lockers: 'lockers', 'First aid': 'aid', 'Play area': 'play', Gateway: 'gate', Landmark: 'landmark' };
const inner = n => P[n] || P[KIND[n]] || P.landmark;
const svg = (n, size, sw) => `<svg width="${size || 22}" height="${size || 22}" viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="${sw || 2}" stroke-linecap="round" stroke-linejoin="round">${inner(n)}</g></svg>`;
return { NAMES: Object.keys(P), KIND, inner, svg, has: n => !!(P[n] || KIND[n]) };
})();
if (typeof module !== 'undefined') module.exports = PARKICON;
