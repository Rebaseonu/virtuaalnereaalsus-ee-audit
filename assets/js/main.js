// Progress bar
window.addEventListener('scroll', () => {
  const s = document.documentElement.scrollTop;
  const h = document.documentElement.scrollHeight - document.documentElement.clientHeight;
  document.getElementById('progress-bar').style.width = (s / h * 100) + '%';
});

// Back to top button
const scrollBtn = document.getElementById('scrollTopBtn');
if (scrollBtn) {
  window.addEventListener('scroll', () => {
    scrollBtn.classList.toggle('show', window.scrollY > 500);
  });
  scrollBtn.addEventListener('click', () => {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  });
}

// Hamburger menüü
const hamburger = document.getElementById('hamburger');
const navMenu = document.getElementById('nav-menu');
const hamburgerIcon = hamburger ? hamburger.querySelector('span') : null;

if (hamburger && navMenu) {
  hamburger.addEventListener('click', () => {
    const isOpen = navMenu.classList.toggle('nav-open');
    hamburger.setAttribute('aria-expanded', isOpen);
    if (hamburgerIcon) hamburgerIcon.textContent = isOpen ? '✕' : '☰';
    else hamburger.textContent = isOpen ? '✕' : '☰';
  });

  // Sulge menüü lingile klõpsates
  navMenu.querySelectorAll('a').forEach(link => {
    link.addEventListener('click', () => {
      navMenu.classList.remove('nav-open');
      hamburger.setAttribute('aria-expanded', 'false');
      if (hamburgerIcon) hamburgerIcon.textContent = '☰';
      else hamburger.textContent = '☰';
    });
  });

  // Sulge menüü väljaspool klõpsates
  document.addEventListener('click', (e) => {
    if (!hamburger.contains(e.target) && !navMenu.contains(e.target)) {
      navMenu.classList.remove('nav-open');
      hamburger.setAttribute('aria-expanded', 'false');
      if (hamburgerIcon) hamburgerIcon.textContent = '☰';
      else hamburger.textContent = '☰';
    }
  });
}

// KKK Accordion
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.faq-item').forEach(item => {
    const btn = item.querySelector('.faq-question');
    if (!btn) return;
    btn.addEventListener('click', () => {
      const isActive = item.classList.contains('active');
      document.querySelectorAll('.faq-item').forEach(i => i.classList.remove('active'));
      if (!isActive) item.classList.add('active');
    });
  });
});

// Sticky TOC – scroll jälgimine
(function () {
  const toc = document.getElementById('stickyToc');
  if (!toc) return;

  // Näita TOC-i kui kasutaja on alla kerinud 200px
  function toggleTocVisibility() {
    toc.classList.toggle('active', window.scrollY > 200);
  }

  // Märgi aktiivne link vastavalt scroll-positsioonile
  const tocLinks = toc.querySelectorAll('a[href^="#"]');
  const headings = [];

  tocLinks.forEach(link => {
    const id = link.getAttribute('href').slice(1);
    const el = document.getElementById(id);
    if (el) headings.push({ el, link });
  });

  let isScrollingByClick = false;
  let scrollTimer;

  // Kliki pealt – lukusta aktiivne link kuni scroll lõpeb
  tocLinks.forEach(link => {
    link.addEventListener('click', () => {
      isScrollingByClick = true;
      tocLinks.forEach(l => l.classList.remove('active'));
      link.classList.add('active');
      clearTimeout(scrollTimer);
      // Oota kuni smooth scroll lõpeb (~1200ms)
      scrollTimer = setTimeout(() => {
        isScrollingByClick = false;
        updateActiveLink();
      }, 1200);
    });
  });

  function updateActiveLink() {
    if (isScrollingByClick) return;
    // Kasuta tegelikku ekraanipositsiooni, mitte offsetTop-i
    const headerHeight = parseInt(getComputedStyle(document.documentElement)
      .getPropertyValue('--header-height')) || 160;
    const threshold = headerHeight + 40;
    let current = null;
    headings.forEach(({ el, link }) => {
      const rect = el.getBoundingClientRect();
      if (rect.top <= threshold) current = link;
    });
    tocLinks.forEach(l => l.classList.remove('active'));
    if (current) current.classList.add('active');
  }

  window.addEventListener('scroll', () => {
    toggleTocVisibility();
    updateActiveLink();
  }, { passive: true });

  // Käivita kohe lehe laadimisel
  toggleTocVisibility();
  updateActiveLink();
})();

// Reveal animatsioon scroll-il
(function () {
  const revealEls = document.querySelectorAll('.reveal');
  if (!revealEls.length) return;
  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('visible');
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.1 });
  revealEls.forEach(el => observer.observe(el));
})();

// Hero pulse efekt
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.hero-pulse img').forEach(image => {
    setTimeout(() => {
      image.classList.add('pulse');
    }, 2800);
  });
});