(() => {
  let frame, pending, previous, shown;
  const path = value => {
    const url = new URL(value, location.href);
    return url.origin === location.origin ? url.pathname + url.search + url.hash : null;
  };
  function navigate(target) {
    document.dispatchEvent(new Event('sonary:navigate'));
    previous = frame.contentDocument || null;
    previous?.dispatchEvent(new Event('sonary:navigate'));
    pending = target;
    window.SonaryLoading?.show(target);
    frame.contentWindow.location.replace(target);
  }
  function go(value, replace = false) {
    const target = path(value);
    if (!target || target === '/' || target.startsWith('/?') || target.startsWith('/auth/')) {
      location.assign(value);
      return;
    }
    if (replace) history.replaceState({sonary: target}, '', target);
    else history.pushState({sonary: target}, '', target);
    navigate(target);
  }
  const syncPreferences = () => {
    if (!frame?.contentDocument) return;
    const child = frame.contentWindow.SonaryPreferences, own = window.SonaryPreferences;
    if (!child || !own) return;
    if (child.theme !== own.theme) child.setTheme(own.theme);
    if (child.language !== own.language) child.setLanguage(own.language);
  };
  function ready(doc) {
    if (!frame || doc !== frame.contentDocument || doc === previous || doc === shown) return;
    const url = path(doc.URL);
    if (!url || !doc.body?.hasAttribute('data-sonary-page')) {
      if (url?.startsWith('/?auth=')) location.replace(url);
      else window.SonaryLoading?.fail();
      return;
    }
    if (pending && path(pending).split('#')[0] !== url.split('#')[0] &&
        !['/track','/playlist/id'].includes(pending)) return;
    shown = doc;
    previous = null;
    pending = null;
    if (url !== path(location.href)) history.replaceState({sonary:url}, '', url);
    document.title = doc.title;
    syncPreferences();
    document.querySelectorAll('.sidebar button[onclick]').forEach(button => {
      const route = {diaryNavBtn:'/diary',calendarNavBtn:'/calendar',playlistsNavBtn:'/playlists'}[button.id];
      if (route && url.split('?')[0] === route) button.setAttribute('aria-current','page');
      else button.removeAttribute('aria-current');
    });
    const avatar = doc.querySelector('.header [data-profile-avatar]');
    const shellAvatar = document.querySelector('.header [data-profile-avatar]');
    if (avatar && shellAvatar && shellAvatar.src !== avatar.src) shellAvatar.src = avatar.src;
    window.SonaryPlayer?.bindDocument(doc);
    for (const selector of ['.add-playlist-list','.playlist-track-picker-list']) {
      const source = doc.querySelector(selector), target = document.querySelector(selector);
      if (source && target) target.replaceChildren(...[...source.childNodes].map(node => node.cloneNode(true)));
    }
    window.SonaryLoading?.ready(doc);
  }
  window.SonaryShell = {go, ready};
  window.SonaryNavigation = {go};
  document.addEventListener('sonary:theme', syncPreferences);
  document.addEventListener('sonary:language', syncPreferences);
  addEventListener('popstate', () => navigate(path(location.href)));
  addEventListener('DOMContentLoaded', () => {
    frame = document.getElementById('sonaryPage');
    history.replaceState({sonary:path(location.href)}, '', location.href);
    const loaded = () => {
      const doc = frame.contentDocument;
      if (!doc) return window.SonaryLoading?.fail();
      if (doc.URL === 'about:blank') return;
      if (!doc.body?.hasAttribute('data-sonary-page')) ready(doc);
      else Promise.resolve(frame.contentWindow.SonaryI18n?.ready).then(() => ready(doc));
    };
    frame.addEventListener('load', loaded);
    if (frame.contentDocument?.readyState === 'complete') loaded();
  });
})();
