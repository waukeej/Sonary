document.addEventListener('DOMContentLoaded', () => {
  const button = document.getElementById('trackMoreBtn');
  const menu = document.getElementById('trackMoreMenu');
  if (!button || !menu) return;
  const close = window.SonaryUI.anchoredMenu(button, menu, 'track-more');
  menu.querySelector('button:nth-of-type(2)')?.addEventListener('click', () => {
    const review = document.querySelector('.track-long-text');
    window.openDeleteMockDialogs?.([review], () => {}, 'отзыв', async () => {
      const page = document.querySelector('.track-detail-page');
      const data = new FormData();
      return window.SonaryDiary.send(page.dataset.deleteUrl, data);
    });
    close();
  });
});
