(() => {
  const showErrors = (root, errors) => {
    root.querySelectorAll('[data-diary-form] [aria-invalid], [data-playlist-form] [aria-invalid]').forEach(field => field.removeAttribute?.('aria-invalid'));
    root.querySelectorAll('[data-track-error]').forEach(el => { el.hidden = true; el.textContent = ''; });
    Object.entries(errors).forEach(([name, message]) => {
      root.elements?.namedItem(name)?.setAttribute?.('aria-invalid','true');
      const node = [...root.querySelectorAll('[data-track-error]')].find(el => el.dataset.trackError === name)
        || root.querySelector('[data-track-error="form"]');
      if (node) { node.textContent = window.SonaryI18n?.translate(message) || message; node.hidden = false; }
      else window.SonaryUI?.notify(message, 'error');
    });
  };
  const send = async (url, data, root = document) => {
    try {
      const tokenResponse = await fetch('/auth/csrf', {credentials:'same-origin',cache:'no-store'});
      if (!tokenResponse.ok) throw new Error('Не удалось выполнить запрос.');
      const token = await tokenResponse.json();
      data.set('csrf_token', token.csrf_token);
      const response = await fetch(url, {method:'POST',credentials:'same-origin',body:data,
        headers:{'X-CSRFToken':token.csrf_token,'Accept':'application/json'}});
      if (response.ok && response.redirected) {
        if (url.includes('/delete') || url.includes('/edit')) window.SonaryPlayer?.refreshQueue?.();
        if (root.id === 'trackCreationForm' && /^\/track\/\d+\/?$/.test(new URL(response.url).pathname)) window.SonaryUI?.notifyNext('Трек создан.');
        if(window.SonaryNavigation) window.SonaryNavigation.go(response.url); else location.assign(response.url); return true; }
      const result = await response.json();
      showErrors(root, result.errors || {form:result.error || 'Не удалось выполнить запрос.'});
    } catch (error) {
      console.error('Diary request failed', error);
      showErrors(root, {form:'Не удалось выполнить запрос. Попробуйте позже.'});
    }
    return false;
  };
  const previewTags = form => {
    const input = form.elements.trackFile;
    if (!input) return;
    const auto = new Map();
    let request;
    form.addEventListener('reset', () => {
      request?.abort();
      auto.clear();
    });
    const read = async (file, signal) => {
      const header = new Uint8Array(await file.slice(0, 10).arrayBuffer());
      if (signal.aborted || header.length !== 10 || String.fromCharCode(...header.slice(0, 3)) !== 'ID3') return;
      const size = 10 + header.slice(6).reduce((n, byte) => n * 128 + byte, 0);
      if (size > 2 * 1024 * 1024 || size > file.size) return;
      const data = new FormData();
      data.set('tag', file.slice(0, size), 'metadata.id3');
      data.set('csrf_token', form.elements.csrf_token.value);
      const response = await fetch('/tracks/metadata', { method: 'POST', body: data, signal });
      if (!response.ok) return;
      const tags = await response.json();
      if (signal.aborted || file !== input.files[0]) return;
      for (const key of ['title', 'artist']) {
        const field = form.elements.namedItem(key);
        if (!field.value && tags[key]) {
          field.value = tags[key];
          auto.set(field, field.value);
        }
      }
    };
    input.addEventListener('change', () => {
      for (const [field, value] of auto) if (field.value === value) field.value = '';
      auto.clear();
      request?.abort();
      request = new AbortController();
      if (input.files[0]) read(input.files[0], request.signal).catch(() => {});
    });
  };
  window.SonaryDiary = {send,showErrors};
  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-diary-form]').forEach(form => {
      previewTags(form);
      form.addEventListener('submit', async event => {
        event.preventDefault();
        const button = form.querySelector('[type="submit"]');
        if (button.disabled) return;
        button.disabled = true;
        form.setAttribute('aria-busy','true');
        try { await send(form.action, new FormData(form), form); }
        finally { button.disabled = false; form.removeAttribute('aria-busy'); }
      });
      const rating = form.querySelector('[name="trackRating"]');
      if (rating) {
        const update = () => { rating.style.setProperty('--rating-fill', (rating.value * 10) + '%'); rating.parentElement.querySelector('output').value = `${rating.value}/10`; };
        rating.addEventListener('input', update); update();
        form.addEventListener('sonary:discard', () => {
          if (form.id === 'trackCreationForm') {
            for (const field of form.querySelectorAll('input:not([type=hidden]), textarea, select')) {
              if (field.tagName === 'SELECT') field.selectedIndex = 0;
              else field.value = field === rating ? '0' : '';
            }
          }
          update();
        });
      }
    });
    const privacy = document.querySelector('.track-private-toggle input');
    privacy?.addEventListener('change', async () => {
      privacy.disabled = true;
      const page = document.querySelector('.track-detail-page');
      const data = new FormData(); data.set('privacy', privacy.checked ? 'private' : 'public');
      if (!await send(`/track/${page.dataset.trackId}/edit`, data)) privacy.checked = !privacy.checked;
      privacy.disabled = false;
    });
  });
})();
