document.addEventListener('DOMContentLoaded', () => {
  const toggleBtn = document.getElementById('toggleMenuBtn');
  const sidebar = document.getElementById('sidebar');
  const storageKey = 'sonary-sidebar-collapsed';

  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener('click', () => {
      const collapsed = document.documentElement.classList.contains('sidebar-expanded');
      try { localStorage.setItem(storageKey, String(collapsed)); } catch {}
      sidebar.classList.add('sidebar-motion');
      document.documentElement.classList.toggle('sidebar-expanded', !collapsed);
    });
  }
});
