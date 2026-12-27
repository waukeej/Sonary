(() => {
  const stage = document.querySelector('.page-stage');
  const layer = stage.querySelector('.page-loading');
  const retry = stage.querySelector('.page-error button');
  let timeout, destination, kind;
  let diarySize = Number(stage.dataset.entries);
  function state(name) {
    clearTimeout(timeout);
    stage.dataset.state = name;
    stage.setAttribute('aria-busy', String(name === 'loading'));
    if (name !== 'loading') layer.replaceChildren();
  }
  function resize() {
    const content = layer.firstElementChild;
    if (!content || !['diary','playlists'].includes(kind)) return;
    const compact = document.documentElement.dataset.diaryView === 'grid';
    const single = kind === 'diary' && diarySize < 2;
    content.classList.toggle('grid-view', compact && !single && stage.clientWidth >= 900);
  }
  function show(url) {
    destination = url;
    kind = new URL(url, location.href).pathname.split('/')[1];
    const template = document.getElementById('loading-' + kind) || document.getElementById('loading-diary');
    layer.replaceChildren(template.content.cloneNode(true));
    state('loading');
    resize();
    // Bound a stalled network request. Successful responses never wait for this timer.
    timeout = setTimeout(fail, 15000);
  }
  function ready(doc) {
    const picker = doc.querySelector('.playlist-track-picker-list');
    if (picker) diarySize = picker.querySelectorAll('.playlist-track-choice').length;
    state('ready');
  }
  function fail() { state('error'); }
  retry.addEventListener('click', () => window.SonaryShell.go(destination, true));
  new ResizeObserver(resize).observe(stage);
  window.SonaryLoading = {show, ready, fail};
  show(location.pathname + location.search + location.hash);
})();
