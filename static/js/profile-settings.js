document.addEventListener('DOMContentLoaded', () => {
  const hero = document.querySelector('.profile-hero');
  const settingsModal = document.getElementById('settingsModal');
  const profileModal = document.getElementById('profileEditModal');
  const profileHeaderModal = document.getElementById('profileHeaderModal');
  if (!hero || !settingsModal || !profileModal || !profileHeaderModal) return;
  let editButton = hero.querySelector('.profile-settings-btn');
  if (!editButton) {
    editButton = document.createElement('button'); editButton.className = 'profile-settings-btn'; editButton.type = 'button'; editButton.title = 'Редактировать профиль'; editButton.setAttribute('aria-label', 'Редактировать профиль'); editButton.innerHTML = '<i class="bi bi-pencil"></i>'; hero.append(editButton);
  }
  const close = (modal) => { window.SonaryModal?.close(modal); };
  editButton.addEventListener('click', (event) => {
    event.stopPropagation();
    profileModal.querySelector('form').reset();
    cropped = false;
    profileModal.querySelector('.profile-edit-preview img').src = hero.querySelector('[data-profile-avatar]').src;
    window.SonaryProfile.clearErrors(profileModal);
    window.SonaryModal?.open(profileModal);
  });
  const openHeaderModal = () => window.SonaryModal?.open(profileHeaderModal);
  hero.addEventListener('click', (event) => { if (!event.target.closest('button')) openHeaderModal(); });
  hero.addEventListener('keydown', (event) => { if (!['Enter', ' '].includes(event.key)) return; event.preventDefault(); openHeaderModal(); });
  document.getElementById('closeProfileHeaderBtn').addEventListener('click', () => close(profileHeaderModal));
  profileHeaderModal.addEventListener('click', (event) => { if (event.target === profileHeaderModal) close(profileHeaderModal); });
  const avatarInput = profileModal.querySelector('input[type="file"]');
  let cropped = false;
  window.SonaryModal.bindEditor(profileModal, '#closeProfileEditBtn, #cancelProfileEditBtn');
  profileModal.addEventListener('sonary:discard', () => {
    cropped = false;
    profileModal.querySelector('.profile-edit-preview img').src = hero.querySelector('[data-profile-avatar]').src;
  });
  avatarInput?.addEventListener('change', () => { cropped = false; });
  avatarInput?.addEventListener('sonary:media-cropped', (event) => {
    cropped = true;
    profileModal.querySelector('.profile-edit-preview img').src = event.detail.previewUrl;
  });
  profileModal.querySelector('form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    if (avatarInput.files.length && !cropped) {
      window.SonaryProfile.showErrors(form, { avatar: 'Сначала примените обрезку изображения.' });
      return;
    }
    if (await window.SonaryProfile.save(form, new FormData(form), form.querySelector('[type="submit"]'))) {
      form.reset();
      cropped = false;
      close(profileModal);
    }
  });
});
