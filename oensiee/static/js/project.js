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

/* Recruit form: each row's MAX is recomputed live as the user fills in the form, based on
   the village's resources/population as of page load (not live-updated) minus whatever is
   already entered in the OTHER rows — so maxing out several units in turn correctly divides
   up the shared resources instead of every row assuming it has all of them to itself. */
window.addEventListener('DOMContentLoaded', () => {
  const form = document.querySelector('.recruit-form');
  if (!form) return;

  const wood = parseFloat(form.dataset.wood);
  const clay = parseFloat(form.dataset.clay);
  const iron = parseFloat(form.dataset.iron);
  const populationRemaining = parseFloat(form.dataset.populationRemaining);

  const rows = Array.from(form.querySelectorAll('.recruit-row')).map(row => ({
    row,
    woodCost: parseFloat(row.dataset.woodCost) || 0,
    clayCost: parseFloat(row.dataset.clayCost) || 0,
    ironCost: parseFloat(row.dataset.ironCost) || 0,
    popCost: parseFloat(row.dataset.popCost) || 0,
    input: row.querySelector('.recruit-quantity-input'),
    maxButton: row.querySelector('.recruit-max-button'),
    hint: row.querySelector('.recruit-max-hint'),
  }));

  function quantityOf(entry) {
    const value = parseInt(entry.input.value, 10);
    return Number.isFinite(value) && value > 0 ? value : 0;
  }

  function recomputeMax() {
    rows.forEach(entry => {
      // Disabled rows (e.g. the building isn't built yet) always stay at 0 — resource
      // math doesn't apply, and the server would reject a recruit here regardless.
      if (entry.input.disabled) {
        entry.input.max = 0;
        if (entry.maxButton) entry.maxButton.dataset.max = 0;
        if (entry.hint) entry.hint.textContent = '(0 max)';
        return;
      }

      let usedWood = 0;
      let usedClay = 0;
      let usedIron = 0;
      let usedPop = 0;
      rows.forEach(other => {
        if (other === entry) return;
        const qty = quantityOf(other);
        usedWood += other.woodCost * qty;
        usedClay += other.clayCost * qty;
        usedIron += other.ironCost * qty;
        usedPop += other.popCost * qty;
      });

      const limits = [];
      if (entry.woodCost > 0) limits.push(Math.floor((wood - usedWood) / entry.woodCost));
      if (entry.clayCost > 0) limits.push(Math.floor((clay - usedClay) / entry.clayCost));
      if (entry.ironCost > 0) limits.push(Math.floor((iron - usedIron) / entry.ironCost));
      if (entry.popCost > 0) limits.push(Math.floor((populationRemaining - usedPop) / entry.popCost));

      const max = Math.max(0, limits.length ? Math.min(...limits) : 0);

      entry.input.max = max;
      if (entry.maxButton) entry.maxButton.dataset.max = max;
      if (entry.hint) entry.hint.textContent = `(${max} max)`;
    });
  }

  rows.forEach(entry => {
    entry.input.addEventListener('input', recomputeMax);
    if (entry.maxButton) {
      entry.maxButton.addEventListener('click', () => {
        entry.input.value = entry.maxButton.dataset.max;
        recomputeMax();
      });
    }
  });

  recomputeMax();
});

/* Send-troops form: the "carry capacity" (Σ haul × quantity, from the selected troops) is
   recomputed live as quantities change, capping the wood/clay/iron gift inputs — same
   live-recompute idea as the recruit form's MAX button above, just keyed on haul instead of
   resource cost. Resource inputs are also only relevant for a "support" movement, so they're
   hidden whenever "attack" is selected. */
window.addEventListener('DOMContentLoaded', () => {
  const form = document.querySelector('.send-troops-form');
  if (!form) return;

  const wood = parseFloat(form.dataset.wood) || 0;
  const clay = parseFloat(form.dataset.clay) || 0;
  const iron = parseFloat(form.dataset.iron) || 0;

  const rows = Array.from(form.querySelectorAll('.send-troops-row')).map(row => ({
    haul: parseFloat(row.dataset.haul) || 0,
    input: row.querySelector('.send-troops-quantity-input'),
  }));

  const resourcesSection = form.querySelector('.send-troops-resources');
  const capacityValue = form.querySelector('#send-troops-capacity-value');
  const resourceInputs = Array.from(form.querySelectorAll('.send-troops-resource-input'));
  const typeRadios = Array.from(form.querySelectorAll('input[name="movement_type"]'));

  function currentQuantity(entry) {
    const value = parseInt(entry.input.value, 10);
    return Number.isFinite(value) && value > 0 ? value : 0;
  }

  function recomputeCapacity() {
    const capacity = rows.reduce((total, entry) => total + entry.haul * currentQuantity(entry), 0);
    if (capacityValue) capacityValue.textContent = Math.floor(capacity);
    resourceInputs.forEach(input => {
      const available = { wood, clay, iron }[input.name] ?? 0;
      input.max = Math.floor(Math.min(capacity, available));
    });
  }

  function updateVisibility() {
    const isSupport = typeRadios.some(radio => radio.checked && radio.value === 'support');
    if (resourcesSection) resourcesSection.style.display = isSupport ? '' : 'none';
  }

  rows.forEach(entry => entry.input.addEventListener('input', recomputeCapacity));
  typeRadios.forEach(radio => radio.addEventListener('change', updateVisibility));

  recomputeCapacity();
  updateVisibility();
});
