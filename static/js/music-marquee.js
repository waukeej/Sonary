(() => {
  const selector = [
    '.player-text > .title', '.player-text > .artist',
    '.track-info > .track-title', '.track-info > .track-artist',
    '.profile-track:not(.profile-empty-card) > section > h3',
    '.profile-track:not(.profile-empty-card) > section > p',
    '.profile-playlist > section > h3', '.playlist-card-info > h2',
    '.add-playlist-name', '#playlistTitle', '.playlist-hero .track-detail-artist'
  ].join(',');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const states = new Map();
  const pending = new Set();
  let frame = 0;

  function schedule(node) {
    pending.add(node);
    if (!frame) frame = requestAnimationFrame(refresh);
  }

  function reset(node, state) {
    state.animation?.cancel();
    state.animation = null;
    node.classList.remove('is-scrolling');
    if (state.run?.parentNode === node) state.run.replaceWith(...state.run.childNodes);
    state.run = null;
  }

  function start(node, state, distance) {
    const run = document.createElement('span');
    run.className = 'music-text-run';
    run.append(...node.childNodes);
    node.append(run);
    node.classList.add('is-scrolling');
    state.run = run;
    const travel = distance * 1000 / 35;
    const duration = 3000 + travel;
    const origin = 'translateX(0)';
    const end = 'translateX(-' + distance + 'px)';
    state.animation = run.animate([
      { transform: origin, offset: 0 },
      { transform: origin, offset: 2000 / duration },
      { transform: end, offset: (2000 + travel) / duration },
      { transform: end, offset: 1 }
    ], { duration, iterations: Infinity, easing: 'linear' });
  }

  function refresh() {
    frame = 0;
    const measure = [];
    for (const node of pending) {
      const state = states.get(node);
      if (!state) continue;
      const text = node.textContent;
      const track = node.closest('[data-track-id]')?.dataset.trackId;
      const width = node.clientWidth;
      const same = state.text === text && state.track === track &&
        state.width === width && state.reduced === reduced.matches;
      if (same && !state.fontChanged && (!state.run || state.run.parentNode === node)) continue;
      // The player may rewrite identical labels when pausing or updating its queue.
      const elapsed = same ? state.animation?.currentTime : 0;
      reset(node, state);
      Object.assign(state, { text, track, width, reduced: reduced.matches, fontChanged: false });
      if (width && text && !reduced.matches) measure.push({ node, state, elapsed });
    }
    pending.clear();
    const moving = [];
    for (const entry of measure) {
      const { node, state } = entry;
      const range = document.createRange();
      range.selectNodeContents(node);
      const distance = Math.ceil(range.getBoundingClientRect().width - node.clientWidth);
      if (distance > 0) moving.push({ ...entry, distance });
      else node.classList.remove('is-scrolling');
    }
    for (const { node, state, elapsed, distance } of moving) {
      start(node, state, distance);
      if (elapsed) state.animation.currentTime = elapsed;
    }
  }

  const sizes = new ResizeObserver(entries => {
    for (const { target } of entries) schedule(target);
  });
  function register(node) {
    if (states.has(node)) return;
    states.set(node, {});
    sizes.observe(node);
    schedule(node);
  }
  function scan(root) {
    if (root.matches(selector)) register(root);
    root.querySelectorAll(selector).forEach(register);
  }

  const changes = new MutationObserver(records => {
    let removed = false;
    for (const record of records) {
      const target = record.target.nodeType === Node.TEXT_NODE
        ? record.target.parentElement : record.target;
      if (!target) continue;
      if (record.type === 'attributes') {
        if (target.matches('.player-bar')) target.querySelectorAll(selector).forEach(schedule);
        continue;
      }
      const label = target.closest(selector);
      if (label) {
        schedule(label);
        continue;
      }
      for (const added of record.addedNodes) if (added.nodeType === Node.ELEMENT_NODE) scan(added);
      if (!removed) removed = [...record.removedNodes].some(n => n.nodeType === Node.ELEMENT_NODE);
    }
    if (removed) {
      for (const [node, state] of states) {
        if (node.isConnected) continue;
        sizes.unobserve(node);
        reset(node, state);
        states.delete(node);
        pending.delete(node);
      }
    }
  });
  scan(document.body);
  changes.observe(document.body, {
    subtree: true, childList: true, characterData: true,
    attributes: true, attributeFilter: ['data-track-id']
  });
  reduced.addEventListener('change', () => states.forEach((_, node) => schedule(node)));
  document.fonts?.addEventListener('loadingdone', () => states.forEach((state, node) => {
    state.fontChanged = true;
    schedule(node);
  }));
})();
