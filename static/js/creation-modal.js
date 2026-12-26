document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-diary-form]').forEach(form => {
    const modal = form.closest('.creation-modal');
    window.SonaryModal.bindEditor(modal, '[data-close-creation], [data-close-review]');
    const open = event => {
      if (event?.target.closest('.is-selection-mode')) return;
      event?.preventDefault();
      event?.stopPropagation();
      window.SonaryModal.open(modal);
      document.body.classList.add('modal-open');
      modal.querySelector('.creation-close').focus();
    };
    const selector = form.id === 'reviewEditForm' ? '.track-edit-btn' : '#addTrackBtn, [data-create-track-card]';
    document.querySelectorAll(selector).forEach(button => {
      button.addEventListener('click', open);
      if (button.tagName !== 'BUTTON') button.addEventListener('keydown', event => {
        if (['Enter', ' '].includes(event.key)) open(event);
      });
    });
    if (form.querySelector('[data-track-error]:not([hidden])')) open();
  });
});
