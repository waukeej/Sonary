document.addEventListener('DOMContentLoaded', () => {
  const button = document.getElementById('viewToggleBtn');
  const content = document.querySelector('.content');
  const tracks = document.getElementById('diaryTrackList');
  const playlistsButton = document.getElementById('playlistsNavBtn');
  const diaryButton = document.getElementById('diaryNavBtn');
  const minWidthForTwoCards = 900;
  const storageKey = 'sonary-content-view';
  let selectedGridView = document.documentElement.dataset.diaryView !== 'list';

  const applyMode = (gridView, persist = false) => {
    if (!button || !content) return;
    content.classList.toggle('grid-view', gridView);
    button.title = gridView ? 'Показать списком' : 'Показать сеткой';
    button.setAttribute('aria-label', button.title);
    window.setBootstrapButtonIcon?.(button, gridView, false);
    if (persist) {
      selectedGridView = gridView;
      document.documentElement.dataset.diaryView = gridView ? 'grid' : 'list';
      if (window.parent !== window && window.parent.SonaryShell) {
        window.parent.document.documentElement.dataset.diaryView = document.documentElement.dataset.diaryView;
      }
      try { localStorage.setItem(storageKey, document.documentElement.dataset.diaryView); } catch {}
    }
  };

  const syncViewToggle = () => {
    if (!button || !content) return;
    const canShowTwoCards = content.clientWidth >= minWidthForTwoCards;
    button.hidden = !canShowTwoCards;
    button.disabled = !!tracks && tracks.querySelectorAll(':scope > .track-card:not([hidden])').length < 2;

    if (!canShowTwoCards) {
      content.classList.remove('grid-view');
      button.classList.remove('is-active');
      window.setBootstrapButtonIcon?.(button, false, false);
      return;
    }

    applyMode(!button.disabled && selectedGridView);
  };

  button?.addEventListener('click', () => {
    if (!button.disabled) applyMode(!selectedGridView, true);
    // Переключатель меняет только вид карточек — он не является выбранным действием.
    button.classList.remove('is-active');
  });

  syncViewToggle();
  if (tracks) {
    new MutationObserver(records => {
      if (records.some(({target}) => target === tracks || target.parentElement === tracks)) syncViewToggle();
    }).observe(tracks, { childList: true, subtree:true, attributes:true, attributeFilter:['hidden'] });
    document.addEventListener('sonary:list-updated', syncViewToggle);
  }
  window.addEventListener('pageshow', syncViewToggle);
  if (content && 'ResizeObserver' in window) {
    new ResizeObserver(syncViewToggle).observe(content);
  } else {
    window.addEventListener('resize', syncViewToggle);
  }

  playlistsButton?.addEventListener('click', () => {
    window.SonaryNavigation.go('/playlists');
  });

  diaryButton?.addEventListener('click', () => {
    window.SonaryNavigation.go('/diary');
  });
});
