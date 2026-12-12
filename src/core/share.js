/* The day plan as plain text to send to the group (via the phone's share sheet).
 * Pure function, no DOM, no network. Nothing is uploaded: the visitor picks the app it goes to.
 * Live posted waits are left out on purpose (the live-data provider's terms don't allow passing the data on).
 * Unit tests: tests/test_share.mjs. Inlined into the app by build.py.
 *
 * d = { park, date (label), hours, stops: [{ time, name, kind, done, note }], mode, credit }
 */
const PARKSHARE = (function () {
  const ICON = { ride: '🎢', show: '🎭', food: '🍴', own: '📍', start: '🚩' };
  const clean = s => String(s == null ? '' : s).replace(/[\r\n\t]+/g, ' ').replace(/\s+/g, ' ').trim();

  function dayText(d) {
    const out = [];
    out.push(clean(`${d.park || 'Park day'}: ${d.date || ''}`).replace(/:\s*$/, ''));
    if (d.hours) out.push(clean(d.hours));
    out.push('');
    for (const s of d.stops || []) {
      if (!s || !s.name) continue;
      const t = clean(s.time), ic = ICON[s.kind] || '•';
      out.push(`${t ? t + '  ' : ''}${ic} ${clean(s.name)}${s.done ? ' ✓' : ''}${s.note ? ' (' + clean(s.note) + ')' : ''}`);
    }
    out.push('');
    out.push((d.mode ? clean(d.mode) + '. ' : '') + 'Times are estimates and shift with live waits.');
    if (d.credit) out.push(clean(d.credit));
    return out.join('\n').replace(/\n{3,}/g, '\n\n').trim();
  }

  return { dayText };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKSHARE;
