const menuToggle = document.querySelector('#menuToggle');
const mobileNav = document.querySelector('#mobileNav');
document.querySelector('#year').textContent = new Date().getFullYear();
menuToggle.addEventListener('click', () => {
  const open = menuToggle.getAttribute('aria-expanded') !== 'true';
  menuToggle.setAttribute('aria-expanded', String(open));
  menuToggle.setAttribute('aria-label', open ? 'Fermer le menu' : 'Ouvrir le menu');
  mobileNav.hidden = !open;
});
mobileNav.querySelectorAll('a').forEach(a => a.addEventListener('click', () => {
  mobileNav.hidden = true;
  menuToggle.setAttribute('aria-expanded', 'false');
}));

// Hero : défilement des photos toutes les 5,5 s ; pas de défilement si le visiteur préfère moins d'animations (HOO-219 : traits et bouton pause retirés)
(() => {
  const slides = [...document.querySelectorAll('.hero-slides li')];
  if (slides.length < 2) return;
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  let i = 0, timer = null;
  const show = n => {
    slides[i].classList.remove('is-active');
    i = (n + slides.length) % slides.length;
    const img = slides[i].querySelector('img'); if (img.loading === 'lazy') img.loading = 'eager';
    slides[i].classList.add('is-active');
  };
  const play = () => { timer = setInterval(() => show(i + 1), 5500); };
  document.addEventListener('visibilitychange', () => { if (document.hidden && timer) { clearInterval(timer); timer = null; } else if (!document.hidden && !timer) play(); });
  slides.slice(1).forEach(li => { const im = li.querySelector('img'); setTimeout(() => { im.loading = 'eager'; }, 1500); });
  play();
})();
