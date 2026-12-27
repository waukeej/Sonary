(() => {
  const duration = 180;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const pending = new WeakMap();
  const open = (modal) => {
    if (!modal) return;
    clearTimeout(pending.get(modal));
    pending.delete(modal);
    modal.hidden = false;
    modal.classList.remove('is-closing');
    modal.classList.add('is-open');
  };
  const close = (modal, afterClose) => {
    if (!modal || modal.hidden || modal.classList.contains('is-closing')) return;
    modal.classList.remove('is-open');
    modal.classList.add('is-closing');
    const finish = () => {
      pending.delete(modal);
      modal.hidden = true;
      modal.classList.remove('is-closing');
      afterClose?.();
    };
    if (reduced.matches) finish();
    else pending.set(modal, setTimeout(finish, duration));
  };
  const swap = (from, to) => {
    close(from);
    open(to);
  };
  const bindEditor = (modal, selector) => {
    const form = modal.querySelector('form');
    const cancel = () => {
      if (modal.hidden || pending.has(modal) || form.matches('[aria-busy=true]')) return;
      form.reset();
      form.querySelectorAll('[data-track-error], .profile-field-error').forEach(node => {
        node.hidden = true;
        node.textContent = '';
      });
      form.querySelectorAll('[data-pending-track]').forEach(node => node.remove());
      form.querySelectorAll('[aria-invalid]').forEach(node => node.removeAttribute('aria-invalid'));
      form.dispatchEvent(new CustomEvent('sonary:discard', {bubbles:true}));
      form.querySelector('.creation-body')?.scrollTo(0,0);
      close(modal);
      document.body.classList.remove('modal-open');
    };
    modal.addEventListener('click', event => {
      if (event.target === modal || event.target.closest(selector)) cancel();
    });
    document.addEventListener('keydown', event => {
      if (event.key !== 'Escape' || event.defaultPrevented || modal.hidden ||
          document.querySelector('#mediaCropModal:not([hidden]), #playlistTrackPicker:not([hidden])')) return;
      event.preventDefault();
      cancel();
    });
  };
  window.SonaryModal = { bindEditor, open, close, swap, duration };
})();
