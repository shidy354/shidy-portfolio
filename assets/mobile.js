/* ==========================================================================
   Shidy Portfolio v2 — Mobile UX Enhancements
   1. Fullscreen Burger Menu Close Button (✕), Active Link State & Footer
   2. Work Page (/work) 3D Rolodex Progress Indicator (1 / 4 + Dots)
   ========================================================================== */
(function () {
  function initMobileNavOverlay() {
    var overlay = document.getElementById('mq-mobile-nav-overlay');
    if (!overlay) return;

    /* 1. Inject Close (✕) Button if not already present */
    if (!document.getElementById('mq-mobile-nav-close')) {
      var closeBtn = document.createElement('button');
      closeBtn.id = 'mq-mobile-nav-close';
      closeBtn.type = 'button';
      closeBtn.setAttribute('aria-label', 'Close menu');
      closeBtn.innerHTML = '&#10005;';
      closeBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        overlay.classList.remove('open');
      });
      overlay.insertBefore(closeBtn, overlay.firstChild);
    }

    /* 2. Highlight active route in Mobile Menu */
    var path = location.pathname.replace(/^\/v2(?=\/|$)/, '').replace(/\/+$/, '') || '/';
    var activeHref = path.startsWith('/project/') || document.getElementById('mq-work-back-btn')
      ? '/work'
      : path;

    overlay.querySelectorAll('a[href]').forEach(function (link) {
      var href = (link.getAttribute('href') || '').replace(/\/+$/, '') || '/';
      if (href === activeHref) {
        link.classList.add('mq-nav-active');
      } else {
        link.classList.remove('mq-nav-active');
      }
    });

    /* 3. Inject subtle copyright footer inside Mobile Menu Drawer */
    if (!document.getElementById('mq-mobile-nav-footer')) {
      var footer = document.createElement('div');
      footer.id = 'mq-mobile-nav-footer';
      footer.textContent = '© 2026 Shidy Nur Kholish. All rights reserved';
      overlay.appendChild(footer);
    }

    /* 4. Close on Escape key */
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && overlay.classList.contains('open')) {
        overlay.classList.remove('open');
      }
    });
  }

  function initWorkRolodexIndicator() {
    var stage = document.getElementById('mq-work-stage');
    if (!stage) return;

    if (document.getElementById('mq-work-rolodex-indicator')) return;

    function syncPhotoRatio() {
      var slug = stage.getAttribute('href').split('/').pop();
      var photo = stage.querySelector('img[alt="' + slug + '"]');
      if (photo && photo.naturalWidth && photo.naturalHeight) {
        stage.style.setProperty('--mq-work-photo-ratio', photo.naturalWidth / photo.naturalHeight);
      }
    }

    stage.addEventListener('load', syncPhotoRatio, true);
    new MutationObserver(syncPhotoRatio).observe(stage, {
      attributes: true,
      attributeFilter: ['href']
    });
    syncPhotoRatio();

    var totalSlots = 4;
    var indicator = document.createElement('div');
    indicator.id = 'mq-work-rolodex-indicator';
    indicator.setAttribute('aria-label', 'Project category progress');

    var countSpan = document.createElement('span');
    countSpan.className = 'mq-rolodex-count';
    countSpan.textContent = '1 / ' + totalSlots;

    var dotsWrap = document.createElement('span');
    dotsWrap.className = 'mq-rolodex-dots';

    var dots = [];
    for (var i = 0; i < totalSlots; i++) {
      (function (idx) {
        var dot = document.createElement('button');
        dot.type = 'button';
        dot.className = 'mq-rolodex-dot' + (idx === 0 ? ' active' : '');
        dot.setAttribute('aria-label', 'Category ' + (idx + 1));
        dot.addEventListener('click', function (e) {
          e.preventDefault();
          e.stopPropagation();
          var docEl = document.documentElement;
          var maxScroll = Math.max(1, docEl.scrollHeight - window.innerHeight);
          var targetY = (idx / (totalSlots - 1)) * maxScroll;
          window.scrollTo({ top: targetY, behavior: 'smooth' });
        });
        dots.push(dot);
        dotsWrap.appendChild(dot);
      })(i);
    }

    var hintSpan = document.createElement('span');
    hintSpan.className = 'mq-rolodex-hint';
    hintSpan.textContent = '↕ Swipe';
    hintSpan.style.cursor = 'pointer';

    indicator.appendChild(countSpan);
    indicator.appendChild(dotsWrap);
    indicator.appendChild(hintSpan);
    document.body.appendChild(indicator);

    function getMaxScroll() {
      var docEl = document.documentElement;
      var bodyEl = document.body;
      var scrollH = Math.max(
        docEl ? docEl.scrollHeight : 0,
        bodyEl ? bodyEl.scrollHeight : 0
      );
      return Math.max(1, scrollH - window.innerHeight);
    }

    function scrollToSlot(idx) {
      var maxScroll = getMaxScroll();
      var clampedIdx = Math.max(0, Math.min(totalSlots - 1, idx));
      var targetY = (clampedIdx / (totalSlots - 1)) * maxScroll;
      window.scrollTo({ top: targetY, behavior: 'smooth' });
    }

    hintSpan.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      var maxScroll = getMaxScroll();
      var curIdx = Math.round((window.scrollY / maxScroll) * (totalSlots - 1));
      var nextIdx = (curIdx + 1) % totalSlots;
      scrollToSlot(nextIdx);
    });

    function syncIndicator() {
      var maxScroll = getMaxScroll();
      var raw = (window.scrollY / maxScroll) * (totalSlots - 1);
      var idx = Math.max(0, Math.min(totalSlots - 1, Math.round(raw)));
      countSpan.textContent = (idx + 1) + ' / ' + totalSlots;
      dots.forEach(function (d, i) {
        if (i === idx) {
          d.classList.add('active');
        } else {
          d.classList.remove('active');
        }
      });
    }

    /* Touch & Mouse-Drag Controller on #mq-work-stage for Mobile & DevTools Emulation */
    var isDragging = false;
    var lastY = 0;
    var totalDragY = 0;
    var velocityY = 0;
    var momentumId = null;

    function stopMomentum() {
      if (momentumId) {
        cancelAnimationFrame(momentumId);
        momentumId = null;
      }
    }

    function applyDeltaY(deltaY) {
      if (!deltaY) return;
      window.scrollBy(0, deltaY);
      window.dispatchEvent(new Event('scroll'));
      syncIndicator();
    }

    function startMomentum() {
      stopMomentum();
      function step() {
        if (Math.abs(velocityY) < 0.5) {
          velocityY = 0;
          momentumId = null;
          return;
        }
        applyDeltaY(velocityY);
        velocityY *= 0.92;
        momentumId = requestAnimationFrame(step);
      }
      if (Math.abs(velocityY) >= 1) {
        momentumId = requestAnimationFrame(step);
      }
    }

    stage.addEventListener('touchstart', function (e) {
      if (!e.touches || e.touches.length !== 1) return;
      stopMomentum();
      isDragging = true;
      lastY = e.touches[0].clientY;
      totalDragY = 0;
      velocityY = 0;
    }, { passive: true });

    stage.addEventListener('touchmove', function (e) {
      if (!isDragging || !e.touches || e.touches.length !== 1) return;
      var curY = e.touches[0].clientY;
      var dy = (lastY - curY) * 1.35;
      lastY = curY;
      totalDragY += Math.abs(dy);
      velocityY = dy;
      e.preventDefault();
      applyDeltaY(dy);
    }, { passive: false });

    stage.addEventListener('touchend', function () {
      if (!isDragging) return;
      isDragging = false;
      startMomentum();
    }, { passive: true });

    stage.addEventListener('mousedown', function (e) {
      if (window.innerWidth >= 810 || e.button !== 0) return;
      stopMomentum();
      isDragging = true;
      lastY = e.clientY;
      totalDragY = 0;
      velocityY = 0;
    });

    window.addEventListener('mousemove', function (e) {
      if (!isDragging || window.innerWidth >= 810) return;
      var curY = e.clientY;
      var dy = (lastY - curY) * 1.35;
      lastY = curY;
      totalDragY += Math.abs(dy);
      velocityY = dy;
      e.preventDefault();
      applyDeltaY(dy);
    });

    window.addEventListener('mouseup', function () {
      if (!isDragging) return;
      isDragging = false;
      startMomentum();
    });

    /* Prevent accidental project navigation when the user swiped/dragged the Rolodex */
    stage.addEventListener('click', function (e) {
      if (totalDragY > 10) {
        e.preventDefault();
        e.stopPropagation();
        totalDragY = 0;
      }
    }, true);

    window.addEventListener('scroll', syncIndicator, { passive: true });
    window.addEventListener('resize', syncIndicator, { passive: true });
    syncIndicator();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      initMobileNavOverlay();
      initWorkRolodexIndicator();
    });
  } else {
    initMobileNavOverlay();
    initWorkRolodexIndicator();
  }
})();
