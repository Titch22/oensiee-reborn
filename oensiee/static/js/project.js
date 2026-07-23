/* Project specific Javascript goes here. */

/* Construction queue countdown — lives here (rather than a per-page inline
   script) because the construction-queue markup comes from the shared
   components/village_header.html partial, included on every village-scoped
   page. Harmless no-op on pages with no .construction-item elements. */
window.addEventListener('DOMContentLoaded', () => {
  const items = document.querySelectorAll('.construction-item');
  if (!items.length) return;

  function formatRemaining(secs) {
    const h = Math.floor(secs / 3600);
    const m = Math.floor((secs % 3600) / 60);
    const s = Math.floor(secs % 60);
    if (h > 0) return `${h}h ${m}m ${String(s).padStart(2, '0')}s`;
    if (m > 0) return `${m}m ${String(s).padStart(2, '0')}s`;
    return `${s}s`;
  }

  let refreshScheduled = false;

  function tick() {
    const now = Date.now();
    items.forEach(item => {
      const timerEl = item.querySelector('.construction-timer');
      if (!timerEl || !timerEl.dataset.finish) return;
      const fillEl = item.querySelector('.construction-progress-fill');
      const finish = new Date(timerEl.dataset.finish).getTime();
      const total = parseInt(timerEl.dataset.total, 10) * 1000;
      const remaining = finish - now;

      if (remaining <= 0) {
        timerEl.textContent = timerEl.dataset.doneLabel || 'Done!';
        if (fillEl) fillEl.style.width = '100%';
        if (!refreshScheduled) {
          refreshScheduled = true;
          // Small grace period so the server has time to finish processing
          // the completed upgrade (and start the next queued one) before reload.
          setTimeout(() => window.location.reload(), 1500);
        }
        return;
      }

      timerEl.textContent = formatRemaining(remaining / 1000);
      if (fillEl && total > 0) {
        const pct = Math.min(100, ((total - remaining) / total) * 100);
        fillEl.style.width = pct + '%';
      }
    });
  }

  tick();
  setInterval(tick, 1000);
});
