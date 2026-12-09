/* Article pages: light "paper" reading by default, optional dark reading.
   The choice is kept in localStorage ("ct-read") and applied as
   <html data-read="dark"> by a one-line script in each page's <head>,
   so the page never flashes the wrong colours. */
(function () {
  var root = document.documentElement;
  var btn = document.querySelector('.read-toggle');
  var paper = document.querySelector('.art-paper');
  if (!btn || !paper) return;
  var text = btn.querySelector('.rt-l');

  function sync() {
    var dark = root.getAttribute('data-read') === 'dark';
    text.textContent = dark ? 'Ανοιχτό φόντο' : 'Σκούρο φόντο';
    btn.setAttribute('aria-label', dark ? 'Ανάγνωση σε ανοιχτό φόντο' : 'Ανάγνωση σε σκούρο φόντο');
  }
  btn.addEventListener('click', function () {
    var dark = root.getAttribute('data-read') !== 'dark';
    if (dark) root.setAttribute('data-read', 'dark'); else root.removeAttribute('data-read');
    try { localStorage.setItem('ct-read', dark ? 'dark' : 'light'); } catch (e) {}
    sync();
  });
  sync();

  // Show the button only while the article text is on screen.
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(function (entries) {
      btn.classList.toggle('show', entries[0].isIntersecting);
    }, { rootMargin: '0px 0px -35% 0px' }).observe(paper);
  } else {
    btn.classList.add('show');
  }
})();
