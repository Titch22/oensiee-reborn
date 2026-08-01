/* Project specific Javascript goes here. */

/* Construction/training/research queue countdown — lives here (rather than a per-page
   inline script) because the queue markup comes from shared components/*.html partials,
   included on every village-scoped page. Harmless no-op on pages with no
   .construction-item elements.

   On fast worlds, dozens of queue items can complete within seconds of each other — reloading
   the page on every single completion made navigation unusable. Instead we only reload
   periodically (see bottom of this block) and, in between, "cheat" client-side: when an
   item's countdown reaches zero we either advance it in place (a recruitment batch training
   its next unit — same item, incrementing completed) or promote the next queued item in the
   same queue to active (construction/research, and a finished recruitment batch), computing
   its countdown from the item that just finished plus its own known duration. This mirrors
   exactly how the server processes these queues, so the illusion holds until the next real
   refresh reconciles everything with the server's actual state. */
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

  function findNextQueuedItem(queueKey, position) {
    if (!queueKey) return null;
    return document.querySelector(
      `.construction-item[data-queue="${queueKey}"][data-position="${position}"]`,
    );
  }

  // Promotes a pending item to active: gives it a real finish time (computed from the
  // item that just preceded it) and flips its active/pending styling. The next tick()
  // picks up its countdown automatically since it now has timerEl.dataset.finish set.
  function activateItem(item, finishMs) {
    const timerEl = item.querySelector('.construction-timer');
    if (!timerEl) return;
    item.classList.remove('construction-item-pending');
    item.classList.add('construction-item-active');
    timerEl.dataset.finish = new Date(finishMs).toISOString();
  }

  // An item has just reached zero with nothing left to repeat (construction/research, or
  // the last unit of a recruitment batch) — try to hand off to whatever's queued behind
  // it; if nothing is queued client-side yet, just leave it showing its done label until
  // the next periodic refresh reveals what comes next.
  function settleItem(item, timerEl, finishMs) {
    timerEl.textContent = timerEl.dataset.doneLabel || 'Done!';
    delete timerEl.dataset.finish;
    const queueKey = item.dataset.queue;
    const position = parseInt(item.dataset.position, 10) || 1;
    const next = findNextQueuedItem(queueKey, position + 1);
    if (next) activateItem(next, finishMs);
  }

  function tick() {
    const now = Date.now();
    items.forEach(item => {
      const timerEl = item.querySelector('.construction-timer');
      if (!timerEl || !timerEl.dataset.finish) return;

      const fillEl = item.querySelector('.construction-progress-fill');
      const total = parseInt(timerEl.dataset.total, 10) * 1000 || 0;
      let finish = new Date(timerEl.dataset.finish).getTime();
      let remaining = finish - now;

      if (remaining <= 0) {
        const quantity = parseInt(item.dataset.quantity, 10);
        const completedEl = item.querySelector('.construction-completed');

        if (completedEl && Number.isFinite(quantity) && total > 0) {
          // Recruitment batch: same item repeats its own countdown once per unit,
          // catching up in one go if several units' worth of time has actually
          // elapsed (e.g. the tab was backgrounded).
          let completed = parseInt(completedEl.textContent, 10) || 0;
          let guard = 0;
          while (finish <= now && completed < quantity && guard < 10000) {
            completed += 1;
            finish += total;
            guard += 1;
          }
          completedEl.textContent = completed;
          if (completed >= quantity) {
            settleItem(item, timerEl, finish);
            if (fillEl) fillEl.style.width = '100%';
            return;
          }
          timerEl.dataset.finish = new Date(finish).toISOString();
          remaining = finish - now;
        } else {
          settleItem(item, timerEl, finish);
          if (fillEl) fillEl.style.width = '100%';
          return;
        }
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

  // Periodic full resync — picks up anything the client-side simulation above can't know
  // about on its own (newly queued items, other players' actions, resource totals, etc.).
  setInterval(() => window.location.reload(), 60000);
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
   resource cost. Each troop row also gets its own MAX button, filling that row's own
   available count (no cross-row resource pool to divide, unlike the recruit form — a
   village's troop counts aren't a shared budget the way wood/clay/iron are). */
window.addEventListener('DOMContentLoaded', () => {
  const form = document.querySelector('.send-troops-form');
  if (!form) return;

  const wood = parseFloat(form.dataset.wood) || 0;
  const clay = parseFloat(form.dataset.clay) || 0;
  const iron = parseFloat(form.dataset.iron) || 0;

  const rows = Array.from(form.querySelectorAll('.send-troops-row')).map(row => ({
    haul: parseFloat(row.dataset.haul) || 0,
    input: row.querySelector('.send-troops-quantity-input'),
    maxButton: row.querySelector('.send-troops-max-button'),
  }));

  const capacityValue = form.querySelector('#send-troops-capacity-value');
  const resourceInputs = Array.from(form.querySelectorAll('.send-troops-resource-input'));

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

  rows.forEach(entry => {
    entry.input.addEventListener('input', recomputeCapacity);
    if (entry.maxButton) {
      entry.maxButton.addEventListener('click', () => {
        entry.input.value = entry.maxButton.dataset.max;
        recomputeCapacity();
      });
    }
  });

  recomputeCapacity();
});
