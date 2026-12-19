/* ============================================================
   The Nigerian Entrepreneur — site behaviour
   Vanilla JS, no dependencies.
   ============================================================ */
(function () {
  'use strict';

  var $  = function (sel, ctx) { return (ctx || document).querySelector(sel); };
  var $$ = function (sel, ctx) { return Array.prototype.slice.call((ctx || document).querySelectorAll(sel)); };

  (function () {
    if (!$('[data-site-loader]')) return;

    var startedAt = Date.now();
    var finished = false;
    var fallbackTimer = setTimeout(finishLoading, 5000);

    function finishLoading() {
      if (finished) return;
      finished = true;
      document.documentElement.classList.add('is-loaded');
    }

    window.addEventListener('load', function () {
      var minimumDuration = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 100 : 500;
      setTimeout(function () {
        clearTimeout(fallbackTimer);
        finishLoading();
      }, Math.max(0, minimumDuration - (Date.now() - startedAt)));
    }, { once: true });
  })();

  /* Official contact destinations used by every reusable social-icon row. */
  var officialLinks = {
    's-x': 'https://x.com/tneforafrica',
    's-yt': 'https://www.youtube.com/@Thenigerianentrepreneur',
    's-ig': 'https://www.instagram.com/the_nigerian_entrepreneur/',
    's-wa': 'https://wa.me/2349040649218'
  };
  Object.keys(officialLinks).forEach(function (className) {
    $$('a.' + className).forEach(function (link) {
      link.href = officialLinks[className];
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
    });
  });

  $$('a[href="tel:+2348000000000"]').forEach(function (link) {
    link.href = 'tel:+2349040649218';
    link.textContent = '0904 064 9218';
  });

  /* ---------------------------------------------------------
     Sponsor banners
     Keep the current creative on screen until the next one has
     completely loaded. Broken campaign images are never displayed.
     --------------------------------------------------------- */
  $$('[data-sponsor-rotation]').forEach(function (rotation) {
    var banners = $$('[data-sponsor-item]', rotation);
    if (!banners.length) return;

    var current = 0;
    var delay = 8000;
    var timer;

    function imageFor(index) {
      return $('[data-sponsor-image]', banners[index]);
    }

    function show(index) {
      var next = banners[index];
      var image = imageFor(index);
      if (!next || !image) return false;

      // complete/naturalWidth covers an image served from cache.
      if (image.complete && image.naturalWidth > 0) {
        banners[current].classList.remove('is-current');
        banners[current].hidden = true;
        next.hidden = false;
        next.classList.add('is-current');
        current = index;
        return true;
      }
      return false;
    }

    function rotate() {
      if (banners.length < 2) return;
      var next = (current + 1) % banners.length;
      var candidate = imageFor(next);
      if (!candidate) return schedule();

      // Set the source on an off-DOM Image. This guarantees a loaded image
      // before the visible banner changes, including after a lazy load.
      var preloader = new Image();
      preloader.onload = function () {
        candidate.src = preloader.src;
        show(next);
        schedule();
      };
      preloader.onerror = function () {
        var currentBanner = banners[current];
        banners[next].remove();
        banners = $$('[data-sponsor-item]', rotation);
        current = banners.indexOf(currentBanner);
        if (current < 0) current = 0;
        schedule();
      };
      preloader.src = candidate.currentSrc || candidate.src;
    }

    function schedule() {
      clearTimeout(timer);
      if (banners.length > 1) timer = setTimeout(rotate, delay);
    }

    // If the first campaign fails, promote the first fully loaded fallback.
    var firstImage = imageFor(current);
    if (firstImage) {
      firstImage.addEventListener('error', function () {
        banners[current].remove();
        banners = $$('[data-sponsor-item]', rotation);
        current = 0;
        if (!banners.length) { rotation.remove(); return; }
        var fallback = imageFor(current);
        if (!fallback) { rotation.remove(); return; }
        var fallbackPreloader = new Image();
        fallbackPreloader.onload = function () {
          fallback.src = fallbackPreloader.src;
          show(current);
          schedule();
        };
        fallbackPreloader.onerror = function () {
          fallback.parentNode.remove();
          banners = $$('[data-sponsor-item]', rotation);
          if (!banners.length) rotation.remove();
          else schedule();
        };
        fallbackPreloader.src = fallback.currentSrc || fallback.src;
      }, { once: true });
    }
    schedule();
  });

  /* ---------------------------------------------------------
     Toast helper
     --------------------------------------------------------- */
  var toastEl = $('.toast');
  var toastTimer;

  function toast(message) {
    if (!toastEl) return;
    toastEl.textContent = '';           /* clear first so ::before still renders */
    toastEl.appendChild(document.createTextNode(message));
    toastEl.classList.add('is-visible');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      toastEl.classList.remove('is-visible');
    }, 7000);
  }

  /* ---------------------------------------------------------
     Theme toggle (light / dark)
     --------------------------------------------------------- */
  var themeBtn = $('#themeToggle');
  function applyTheme(t) {
    document.documentElement.setAttribute('data-theme', t);
    if (themeBtn) {
      themeBtn.setAttribute('aria-pressed', t === 'dark' ? 'true' : 'false');
      themeBtn.setAttribute('aria-label', t === 'dark' ? 'Switch to light mode' : 'Switch to dark mode');
    }
  }
  applyTheme(document.documentElement.getAttribute('data-theme') || 'light');
  if (themeBtn) {
    themeBtn.addEventListener('click', function () {
      var next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      applyTheme(next);
      try { localStorage.setItem('theme', next); } catch (e) {}
    });
  }

  /* ---------------------------------------------------------
     Header: dropdown menus (desktop) / accordion (mobile)
     --------------------------------------------------------- */
  var nav = $('#nav');
  var navToggle = $('#navToggle');
  var menuItems = $$('.nav__item.has-menu');

  function closeAllMenus(except) {
    menuItems.forEach(function (item) {
      if (item !== except) item.classList.remove('is-open');
    });
  }

  menuItems.forEach(function (item) {
    var trigger = $('.nav__trigger', item);
    if (!trigger) return;

    trigger.addEventListener('click', function (e) {
      e.stopPropagation();
      var isOpen = item.classList.contains('is-open');
      closeAllMenus(item);
      item.classList.toggle('is-open', !isOpen);
      trigger.setAttribute('aria-expanded', String(!isOpen));
    });
  });

  var navBackdrop = $('#navBackdrop');
  var navClose = $('#navClose');

  function setDrawer(open) {
    if (!nav || !navToggle) return;
    nav.classList.toggle('is-open', open);
    navToggle.classList.toggle('is-open', open);
    navToggle.setAttribute('aria-expanded', String(open));
    navToggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    if (navBackdrop) navBackdrop.hidden = !open;
    document.documentElement.classList.toggle('no-scroll', open);
    if (!open) closeAllMenus(null);
  }

  if (navToggle && nav) {
    navToggle.addEventListener('click', function () {
      setDrawer(!nav.classList.contains('is-open'));
    });
    if (navBackdrop) navBackdrop.addEventListener('click', function () { setDrawer(false); });
    if (navClose) navClose.addEventListener('click', function () { setDrawer(false); });
    $$('a', nav).forEach(function (a) {
      a.addEventListener('click', function () { setDrawer(false); });
    });
    window.addEventListener('resize', function () {
      if (window.innerWidth > 1100 && nav.classList.contains('is-open')) setDrawer(false);
    });
  }

  document.addEventListener('click', function (e) {
    if (!e.target.closest('.nav__item')) closeAllMenus(null);
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      closeAllMenus(null);
      setDrawer(false);
      var panel = $('#searchPanel');
      if (panel) panel.classList.remove('is-open');
    }
  });

  /* ---------------------------------------------------------
     Search panel
     --------------------------------------------------------- */
  var searchToggle = $('#searchToggle');
  var searchPanel  = $('#searchPanel');

  if (searchToggle && searchPanel) {
    searchToggle.addEventListener('click', function () {
      var open = searchPanel.classList.toggle('is-open');
      if (open) {
        var input = $('input', searchPanel);
        if (input) setTimeout(function () { input.focus(); }, 60);
      }
    });
  }

  $$('form[data-search]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var q = ($('input', form) || {}).value || '';
      if (!q.trim()) { toast('Type something to search first.'); return; }
      // Real site search: the form carries the action (/search/ by default)
      // so pages with static search markup keep working too.
      var action = form.getAttribute('action') || '/search/';
      window.location.href = action + '?q=' + encodeURIComponent(q.trim());
    });
  });

  /* ---------------------------------------------------------
     Category chip filters
     --------------------------------------------------------- */
  $$('[data-filter-group]').forEach(function (group) {
    var targetSel = group.getAttribute('data-filter-group');
    var scope     = targetSel === 'this' ? group.closest('[data-filter-scope]') : document;
    var items     = $$('[data-tags]', scope);
    var chips     = $$('.chip', group);
    var empty     = $('[data-empty]', scope);

    chips.forEach(function (chip) {
      chip.addEventListener('click', function () {
        chips.forEach(function (c) { c.classList.remove('is-active'); });
        chip.classList.add('is-active');

        var value = chip.getAttribute('data-filter');
        var shown = 0;

        items.forEach(function (item) {
          var tags = (item.getAttribute('data-tags') || '').toLowerCase();
          var match = value === 'all' || tags.split(/\s+/).indexOf(value.toLowerCase()) > -1;
          // Extra cards are hidden in the default home feed, but
          // become available whenever their category is selected.
          var isExtra = item.hasAttribute('data-filter-extra');
          var shouldShow = match && !(value === 'all' && isExtra);
          item.hidden = !shouldShow;
          item.style.display = shouldShow ? '' : 'none';
          if (shouldShow) shown++;
        });

        if (empty) empty.hidden = shown !== 0;
      });
    });
  });

  /* ---------------------------------------------------------
     Deep links: honour ?filter=<value> in the URL so header /
     footer category links land with the right chip active
     instead of always showing "All".
     --------------------------------------------------------- */
  try {
    var initialFilter = new URLSearchParams(window.location.search).get('filter');
    if (initialFilter) {
      initialFilter = initialFilter.toLowerCase();
      var deepLinkChip = $$('.chip[data-filter]').filter(function (c) {
        return (c.getAttribute('data-filter') || '').toLowerCase() === initialFilter;
      })[0];
      if (deepLinkChip) deepLinkChip.click();
    }
  } catch (e) {}

  /* ---------------------------------------------------------
     "Load more" reveal
     --------------------------------------------------------- */
  $$('[data-more-btn]').forEach(function (btn) {
    // The button sits below the card grid, so use the surrounding page
    // filter scope rather than the button's own wrapper.
    var scope = btn.closest('[data-filter-scope]') || btn.closest('[data-more-scope]') || document;

    // Nothing left to reveal (section already fully loaded) — hide the button.
    if (!$$('[data-more-item][hidden]', scope).length) { btn.remove(); return; }

    btn.addEventListener('click', function (event) {
      // Keep this control entirely client-side even when a parent container
      // or a third-party script attaches its own navigation behaviour.
      event.preventDefault();
      event.stopPropagation();

      var hidden = $$('[data-more-item][hidden]', scope);
      var size  = parseInt(btn.getAttribute('data-batch'), 10) || 4;
      var batch = hidden.slice(0, size);

      batch.forEach(function (item) {
        item.hidden = false;
        item.classList.add('reveal', 'is-in');
      });

      // Remove the button once the last batch has been revealed so it never
      // lingers with nothing left to load.
      if (hidden.length <= batch.length) btn.remove();
      else toast('Showing more articles');

      // keep any active filter applied to the newly revealed items
      // Only re-apply client-side filters (buttons with data-filter).
      // Category-page chips are <a href> links — clicking them would
      // reload the page and undo the reveal we just did.
      var activeChip = $('.chip.is-active');
      if (activeChip && activeChip.hasAttribute('data-filter') && activeChip.getAttribute('data-filter') !== 'all') activeChip.click();
    });
  });

  /* ---------------------------------------------------------
     AJAX "Load more" for category pages
     Fetches the next batch of cards from the server without
     reloading the page, then injects them into the grid.
     --------------------------------------------------------- */
  $$('[data-ajax-more]').forEach(function (btn) {
    var container = btn.closest('[data-ajax-more-container]');
    // Target: the article-stack inside the nearest filter scope,
    // or fall back to the .cat-grid itself.
    var scope = document.querySelector('[data-filter-scope]');
    var target = scope
      ? (scope.querySelector('.article-stack') || scope.querySelector('.cat-grid'))
      : null;

    btn.addEventListener('click', function () {
      var url    = btn.getAttribute('data-url');
      var page   = parseInt(btn.getAttribute('data-page') || '1', 10);
      var filter = btn.getAttribute('data-filter') || '';

      var qs = '?page=' + page;
      if (filter && filter !== 'all') qs += '&filter=' + encodeURIComponent(filter);

      btn.disabled = true;
      btn.textContent = 'Loading…';

      fetch(url + qs, {
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
      })
        .then(function (res) {
          if (!res.ok) throw new Error('Server error ' + res.status);
          return res.json();
        })
        .then(function (data) {
          if (!data.ok || !data.html.trim()) throw new Error('No more articles');

          var tmp = document.createElement('div');
          tmp.innerHTML = data.html;

          /* Append every returned card into the grid — no page navigation */
          Array.prototype.forEach.call(tmp.children, function (node) {
            node.classList.add('reveal');
            if (target) {
              target.appendChild(node);
            } else if (container) {
              container.parentNode.insertBefore(node, container);
            }
            /* Trigger reveal animation on next frame */
            requestAnimationFrame(function () { node.classList.add('is-in'); });
          });

          if (data.has_more) {
            btn.setAttribute('data-page', data.next_page);
            btn.disabled = false;
            btn.textContent = 'Load more articles';
          } else {
            if (container) container.remove();
            else btn.remove();
            toast('All articles loaded');
          }
        })
        .catch(function (err) {
          btn.disabled = false;
          btn.textContent = 'Load more articles';
          toast(err.message === 'No more articles'
            ? 'No more articles to show'
            : 'Could not load more articles — please try again');
        });
    });
  });

  /* ---------------------------------------------------------
     Forms: newsletter / subscribe / contact
     --------------------------------------------------------- */
  var emailPattern = /^[^\s@]+@[^\s@]+\.[a-z]{2,}$/i;

  function validEmail(value) { return emailPattern.test(value.trim()); }

  $$('form[data-newsletter]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var input = $('input[type="email"]', form);
      var status = $('[data-form-status]', form);
      var submitButton = $('button[type="submit"]', form);
      var value = input ? input.value : '';

      if (!validEmail(value)) {
        if (status) { status.textContent = 'Please enter a valid email address.'; status.style.color = '#dc2626'; status.classList.add('is-visible'); }
        if (input) input.focus();
        return;
      }

      if (submitButton) submitButton.disabled = true;
      fetch(form.action, {
        method: 'POST',
        body: new FormData(form),
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
        credentials: 'same-origin'
      }).then(function (response) {
        return response.json().then(function (data) {
          if (!response.ok || !data.ok) throw new Error(data.error || 'Subscription failed. Please try again.');
          if (status) {
            status.textContent = data.message;
            status.style.color = '';
            status.classList.add('is-visible');
          }
          form.reset();
          toast(data.message);
        }, function () {
          throw new Error('We couldn’t subscribe you right now. Please try again.');
        });
      }).catch(function (error) {
        if (status) {
          status.textContent = error.message || 'We couldn’t subscribe you right now. Please try again.';
          status.style.color = '#dc2626';
          status.classList.add('is-visible');
        }
      }).finally(function () {
        if (submitButton) submitButton.disabled = false;
      });
    });
  });

  $$('form[data-contact]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var status = $('[data-form-status]', form);
      var required = $$('[required]', form);
      var firstBad = null;

      required.forEach(function (field) {
        var ok = field.type === 'checkbox' ? field.checked : field.value.trim() !== '';
        field.style.borderColor = ok ? '' : '#ef4444';
        if (!ok && !firstBad) firstBad = field;
      });

      var emailField = $('input[type="email"]', form);
      if (emailField && !validEmail(emailField.value)) {
        emailField.style.borderColor = '#ef4444';
        if (!firstBad) firstBad = emailField;
      }

      var whatsappField = $('input[name="whatsapp"]', form);
      if (whatsappField) {
        var whatsappDigits = whatsappField.value.replace(/\D/g, '');
        if (whatsappDigits.length < 7 || whatsappDigits.length > 15) {
          whatsappField.style.borderColor = '#ef4444';
          if (!firstBad) firstBad = whatsappField;
        }
      }

      if (firstBad) {
        if (status) { status.textContent = 'Please complete the highlighted fields.'; status.style.color = '#dc2626'; status.classList.add('is-visible'); }
        firstBad.focus();
        return;
      }

      var submitButton = $('button[type="submit"]', form);
      if (submitButton) submitButton.disabled = true;
      fetch(form.action, {
        method: 'POST',
        body: new FormData(form),
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
      }).then(function (response) {
        return response.json().catch(function () { return { ok: false, error: 'We could not send your message right now.' }; });
      }).then(function (result) {
        if (status) {
          status.textContent = result.ok ? result.message : (result.error || 'We could not send your message right now.');
          status.style.color = result.ok ? '' : '#dc2626';
          status.classList.add('is-visible');
        }
        if (result.ok) { form.reset(); toast('Message sent successfully'); }
      }).catch(function () {
        if (status) { status.textContent = 'We could not send your message right now. Please try again.'; status.style.color = '#dc2626'; status.classList.add('is-visible'); }
      }).finally(function () {
        if (submitButton) submitButton.disabled = false;
      });
    });

    $$('input, select, textarea', form).forEach(function (field) {
      field.addEventListener('input', function () { field.style.borderColor = ''; });
    });
  });

  /* ---------------------------------------------------------
     Share / copy link
     --------------------------------------------------------- */
  var copyBtn = $('[data-copy-link]');
  if (copyBtn) {
    copyBtn.addEventListener('click', function () {
      var url = window.location.href;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(function () { toast('Link copied to clipboard'); });
      } else {
        var tmp = document.createElement('input');
        tmp.value = url;
        document.body.appendChild(tmp);
        tmp.select();
        try { document.execCommand('copy'); toast('Link copied to clipboard'); }
        catch (err) { toast('Copy failed — please copy the address bar'); }
        document.body.removeChild(tmp);
      }
    });
  }

  /* ---------------------------------------------------------
     Reveal on scroll (with a safety net so content can never
     stay hidden if an observer callback is missed)
     --------------------------------------------------------- */
  var revealables = $$('.reveal');
  var revealAll = function () {
    revealables.forEach(function (el) { el.classList.add('is-in'); });
  };

  if ('IntersectionObserver' in window && revealables.length) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-in');
          io.unobserve(entry.target);
        }
      });
    }, { rootMargin: '0px 0px -60px 0px', threshold: .08 });

    revealables.forEach(function (el, i) {
      el.style.transitionDelay = Math.min(i % 6, 5) * 60 + 'ms';
      io.observe(el);
    });

    setTimeout(revealAll, 1600);
  }

  /* ---------------------------------------------------------
     Editorial story hero
     --------------------------------------------------------- */
  $$('[data-editorial-hero]').forEach(function (hero) {
    var slides = $$('[data-hero-slide]', hero);
    var dots = $$('[data-hero-dot]', hero);
    var count = $('[data-hero-count]', hero);
    var previous = $('[data-hero-previous]', hero);
    var next = $('[data-hero-next]', hero);
    if (slides.length < 2) return;
    hero.classList.add('is-enhanced');

    var current = 0;
    var timer = null;
    var autoAdvanceDelay = 10000;
    var reducedMotion = window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    function show(index) {
      current = (index + slides.length) % slides.length;
      slides.forEach(function (slide, i) {
        slide.hidden = i !== current;
      });
      dots.forEach(function (dot, i) {
        var active = i === current;
        dot.classList.toggle('is-active', active);
        dot.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      if (count) count.textContent = (current + 1) + ' / ' + slides.length;
    }

    function stop() {
      if (timer) window.clearTimeout(timer);
      timer = null;
    }

    function start() {
      stop();
      if (!reducedMotion && !document.hidden) {
        timer = window.setTimeout(function advance() {
          show(current + 1);
          start();
        }, autoAdvanceDelay);
      }
    }

    if (previous) previous.addEventListener('click', function () {
      show(current - 1);
      start();
    });
    if (next) next.addEventListener('click', function () {
      show(current + 1);
      start();
    });
    dots.forEach(function (dot) {
      dot.addEventListener('click', function () {
        show(parseInt(dot.getAttribute('data-hero-dot'), 10));
        start();
      });
    });

    hero.addEventListener('focusin', stop);
    hero.addEventListener('focusout', start);
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) stop();
      else start();
    });

    show(0);
    start();
  });

  /* ---------------------------------------------------------
     Category cards — mad coverflow carousel
     Progressively enhances the static .cat-cards grid inside any
     [data-carousel] section into a 3D, draggable, auto-rotating
     carousel. Leaves the accessible grid untouched for no-JS and
     reduced-motion visitors.
     --------------------------------------------------------- */
  function initCategoryCarousel(track) {
    var slides = $$('.cat-card', track);
    var n = slides.length;
    if (n < 3) return;

    // Carousel cards own their positioning via JS transforms.
    // Remove reveal-animation hooks so hover/focus can never trigger
    // a conflicting transform or transition-delay from the reveal system.
    slides.forEach(function (slide) {
      slide.classList.remove('reveal');
      slide.classList.add('is-in');
      slide.style.transitionDelay = '0ms';
    });

    var wrap = document.createElement('div');
    wrap.className = 'carousel';
    wrap.setAttribute('tabindex', '0');
    wrap.setAttribute('role', 'region');
    wrap.setAttribute('aria-roledescription', 'carousel');
    wrap.setAttribute('aria-label', 'Browse categories');
    track.parentNode.insertBefore(wrap, track);
    wrap.appendChild(track);
    track.classList.add('cat-cards--carousel');

    function arrowBtn(dir, label, path) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'carousel__arrow carousel__arrow--' + dir;
      b.setAttribute('aria-label', label);
      b.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + path + '"/></svg>';
      return b;
    }
    var prevBtn = arrowBtn('prev', 'Previous category', 'M15 6l-6 6 6 6');
    var nextBtn = arrowBtn('next', 'Next category', 'M9 6l6 6-6 6');
    wrap.appendChild(prevBtn);
    wrap.appendChild(nextBtn);

    var dots = document.createElement('div');
    dots.className = 'carousel__dots';
    dots.setAttribute('role', 'tablist');
    dots.setAttribute('aria-label', 'Category slides');
    var dotEls = slides.map(function (slide, i) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'carousel__dot';
      var title = $('h3', slide);
      b.setAttribute('aria-label', 'Show ' + (title ? title.textContent : 'slide ' + (i + 1)));
      b.addEventListener('click', function () { goTo(i); kick(); });
      dots.appendChild(b);
      return b;
    });
    wrap.appendChild(dots);

    var current = 0;

    function layout() {
      var w = wrap.clientWidth || 900;
      var spacing = Math.max(130, Math.min(w * 0.23, 260));
      slides.forEach(function (slide, i) {
        var d = i - current;
        d = ((d % n) + n) % n;
        if (d > n / 2) d -= n;
        var ad = Math.abs(d);
        var tx = d * spacing;
        var tz = -ad * 170;
        var ry = d * -28;
        var sc = Math.max(0.6, 1 - ad * 0.16);
        var op = ad > 2 ? 0 : 1 - ad * 0.3;
        slide.style.transform = 'translate(-50%,-50%) translate3d(' + tx + 'px,0,' + tz + 'px) rotateY(' + ry + 'deg) scale(' + sc + ')';
        slide.style.opacity = String(op);
        slide.style.zIndex = String(100 - ad);
        slide.style.pointerEvents = ad > 2 ? 'none' : 'auto';
        slide.classList.toggle('is-active', d === 0);
        slide.setAttribute('aria-hidden', d === 0 ? 'false' : 'true');
        slide.tabIndex = d === 0 ? 0 : -1;
      });
      dotEls.forEach(function (dot, i) { dot.classList.toggle('is-active', i === current); });
    }

    function goTo(i) { current = ((i % n) + n) % n; layout(); }
    function next() { goTo(current + 1); }
    function prev() { goTo(current - 1); }

    nextBtn.addEventListener('click', function () { next(); kick(); });
    prevBtn.addEventListener('click', function () { prev(); kick(); });

    slides.forEach(function (slide, i) {
      slide.addEventListener('click', function (e) {
        if (i !== current) { e.preventDefault(); goTo(i); kick(); }
      });
    });

    wrap.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowRight') { next(); kick(); }
      else if (e.key === 'ArrowLeft') { prev(); kick(); }
    });

    // Drag / swipe support (mouse + touch via Pointer Events)
    var dragStartX = null, dragging = false, dragMoved = false;
    wrap.addEventListener('pointerdown', function (e) {
      dragging = true; dragMoved = false; dragStartX = e.clientX;
    });
    wrap.addEventListener('pointermove', function (e) {
      if (!dragging) return;
      if (Math.abs(e.clientX - dragStartX) > 6) dragMoved = true;
    });
    window.addEventListener('pointerup', function (e) {
      if (!dragging) return;
      dragging = false;
      if (!dragMoved) return;
      var dx = e.clientX - dragStartX;
      if (Math.abs(dx) > 40) { dx < 0 ? next() : prev(); kick(); }
    });

    // Autoplay — paused on hover/focus/hidden tab, off for reduced motion
    var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var timer = null;
    function start() { if (reduced) return; stop(); timer = setInterval(next, 3800); }
    function stop() { if (timer) clearInterval(timer); timer = null; }
    function kick() { start(); }
    wrap.addEventListener('mouseenter', stop);
    wrap.addEventListener('mouseleave', start);
    wrap.addEventListener('focusin', stop);
    wrap.addEventListener('focusout', start);
    document.addEventListener('visibilitychange', function () {
      document.hidden ? stop() : start();
    });

    var resizeTimer;
    window.addEventListener('resize', function () {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(layout, 120);
    });

    layout();
    start();
  }

  if (!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)) {
    $$('[data-carousel] .cat-cards').forEach(initCategoryCarousel);
  }

  /* ---------------------------------------------------------
     Inline CTA subscribe buttons (CTA bands on category pages)
     --------------------------------------------------------- */
  window.TNE_subscribe = function (btn) {
    var wrap = btn.closest('.cta__form');
    var input = wrap ? $('input', wrap) : null;
    var value = input ? input.value : '';

    if (!validEmail(value)) {
      toast('Please enter a valid email address.');
      if (input) input.focus();
      return;
    }
    if (input) input.value = '';
    toast('Subscribed — you’ll hear from us soon!');
  };

  /* ---------------------------------------------------------
     Custom toast events (used by inline buttons)
     --------------------------------------------------------- */
  document.addEventListener('tne:toast', function (e) {
    toast(e.detail || 'Done');
  });

  /* ---------------------------------------------------------
     Back to top
     --------------------------------------------------------- */
  var toTop = $('.to-top');
  if (toTop) {
    window.addEventListener('scroll', function () {
      toTop.classList.toggle('is-visible', window.scrollY > 500);
    }, { passive: true });

    toTop.addEventListener('click', function () {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }

  /* ---------------------------------------------------------
     Scroll-spy for legal page table of contents
     --------------------------------------------------------- */
  var tocLinks = $$('[data-spy] a');
  if (tocLinks.length && 'IntersectionObserver' in window) {
    var sections = tocLinks
      .map(function (link) { return document.getElementById(link.getAttribute('href').slice(1)); })
      .filter(Boolean);

    var spy = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        tocLinks.forEach(function (l) {
          l.classList.toggle('is-active', l.getAttribute('href') === '#' + entry.target.id);
        });
      });
    }, { rootMargin: '-90px 0px -70% 0px' });

    sections.forEach(function (s) { spy.observe(s); });
  }

  /* ---------------------------------------------------------
     Footer year
     --------------------------------------------------------- */
  $$('[data-year]').forEach(function (el) {
    el.textContent = new Date().getFullYear();
  });

  /* ---------------------------------------------------------
     404: search -> go home with query
     --------------------------------------------------------- */
  var nfForm = $('#nfSearch');
  if (nfForm) {
    nfForm.addEventListener('submit', function (e) {
      e.preventDefault();
      var q = ($('input', nfForm) || {}).value || '';
      toast(q.trim() ? 'Searching for “' + q.trim() + '”…' : 'Type something to search first.');
    });
  }

  /* ---------------------------------------------------------
     DESIGN LAYER v3 — "Emerald Luxe" motion enhancements
     Cursor spotlight on heroes, 3D tilt on cards, magnetic
     buttons. Purely progressive: no-ops where unsupported and
     disabled entirely under prefers-reduced-motion.
     --------------------------------------------------------- */
  (function luxeEnhance() {
    var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduce) return;

    /* --- hero cursor spotlight (desktop pointers only) --- */
    var fine = window.matchMedia && window.matchMedia('(pointer: fine)').matches;
    if (fine) {
      $$('.page-hero').forEach(function (hero) {
        var glow = document.createElement('span');
        glow.setAttribute('aria-hidden', 'true');
        glow.style.cssText =
          'position:absolute;inset:0;pointer-events:none;z-index:-1;opacity:0;' +
          'transition:opacity .35s ease;' +
          'background:radial-gradient(340px 340px at var(--mx,50%) var(--my,50%), rgba(232,198,106,.22), transparent 65%);';
        hero.style.position = hero.style.position || 'relative';
        hero.appendChild(glow);
        hero.addEventListener('pointermove', function (e) {
          var r = hero.getBoundingClientRect();
          glow.style.setProperty('--mx', ((e.clientX - r.left) / r.width * 100) + '%');
          glow.style.setProperty('--my', ((e.clientY - r.top) / r.height * 100) + '%');
          glow.style.opacity = '1';
        });
        hero.addEventListener('pointerleave', function () { glow.style.opacity = '0'; });
      });
    }

    /* --- 3D tilt on cards --- */
    if (fine) {
      var TILT = '.feature-card, .cat-card, .service-card';
      $$(TILT).forEach(function (card) {
        // Never tilt cards inside the coverflow carousel — the inline
        // transform would override the carousel's JS positioning and make
        // the cards scatter out of place on hover.
        if (card.closest('.cat-cards--carousel')) return;
        card.style.transformStyle = 'preserve-3d';
        card.addEventListener('pointermove', function (e) {
          var r = card.getBoundingClientRect();
          var px = (e.clientX - r.left) / r.width - 0.5;
          var py = (e.clientY - r.top) / r.height - 0.5;
          card.style.transform =
            'perspective(900px) rotateX(' + (-py * 4).toFixed(2) + 'deg) rotateY(' + (px * 5).toFixed(2) + 'deg) translateY(-6px)';
        });
        card.addEventListener('pointerleave', function () { card.style.transform = ''; });
      });
    }

    /* --- magnetic primary buttons --- */
    if (fine) {
      $$('.btn--primary').forEach(function (btn) {
        btn.addEventListener('pointermove', function (e) {
          var r = btn.getBoundingClientRect();
          var x = (e.clientX - (r.left + r.width / 2)) * 0.18;
          var y = (e.clientY - (r.top + r.height / 2)) * 0.28;
          btn.style.transform = 'translate(' + x.toFixed(1) + 'px,' + (y - 2).toFixed(1) + 'px)';
        });
        btn.addEventListener('pointerleave', function () { btn.style.transform = ''; });
      });
    }
  })();

  /* ---------------------------------------------------------
     Sponsor Ad Modal
     — Pulls ALL active sponsored ads from DB via Django context
     — Opens 1.8s after page load
     — Rotates every 15 seconds with animated progress bar
     — CSS opacity/transform crossfade (no display toggling)
     --------------------------------------------------------- */
  (function () {
    var modal = document.getElementById('spModal');
    if (!modal) return;

    var items       = $$('[data-sponsor-item]', modal);
    var dots        = $$('[data-sp-dot]', modal);
    var progressBar = document.getElementById('spProgressBar');
    var counterEl   = document.getElementById('spCurrentNum');
    var total       = items.length;
    var current     = 0;
    var rotateTimer = null;
    var progTimer   = null;
    var ROTATE_MS   = 15 * 1000; /* 15 seconds per ad */
    var reduced     = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    /* ---- open ---- */
    function openModal() {
      modal.classList.add('is-open');
      modal.removeAttribute('hidden');
      document.body.classList.add('sp-modal-open');
      modal.focus();
      if (total > 1) {
        startRotation();
        startProgress();
      }
    }

    /* ---- close ---- */
    function closeModal() {
      modal.classList.remove('is-open');
      stopRotation();
      stopProgress();
      modal.addEventListener('transitionend', function handler() {
        modal.setAttribute('hidden', '');
        document.body.classList.remove('sp-modal-open');
        modal.removeEventListener('transitionend', handler);
      }, { once: true });
    }

    /* ---- open 1.8s after load ---- */
    window.addEventListener('load', function () {
      setTimeout(openModal, 1800);
    }, { once: true });

    /* ---- close triggers ---- */
    modal.addEventListener('click', function (e) {
      if (e.target.closest('[data-sp-close]')) closeModal();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && modal.classList.contains('is-open')) closeModal();
    });

    /* ---- go to slide N ---- */
    function goTo(index) {
      if (total < 2) return;
      var next = ((index % total) + total) % total;
      if (next === current) return;

      /* outgoing */
      items[current].classList.remove('is-current');
      items[current].classList.add('is-leaving');
      if (dots[current]) dots[current].classList.remove('is-active');

      var leaving = items[current];
      setTimeout(function () { leaving.classList.remove('is-leaving'); }, 540);

      /* incoming */
      current = next;
      items[current].classList.add('is-current');
      if (dots[current]) dots[current].classList.add('is-active');

      /* update counter */
      if (counterEl) counterEl.textContent = current + 1;
    }

    /* ---- progress bar ---- */
    function startProgress() {
      stopProgress();
      if (!progressBar || reduced) return;
      progressBar.style.transition = 'none';
      progressBar.style.width = '0%';
      requestAnimationFrame(function () {
        requestAnimationFrame(function () {
          progressBar.style.transition = 'width ' + ROTATE_MS + 'ms linear';
          progressBar.style.width = '100%';
        });
      });
    }

    function stopProgress() {
      if (!progressBar) return;
      progressBar.style.transition = 'none';
      progressBar.style.width = '0%';
    }

    /* ---- rotation ---- */
    function startRotation() {
      stopRotation();
      rotateTimer = setInterval(function () {
        goTo(current + 1);
        startProgress();
      }, ROTATE_MS);
    }
    function stopRotation() {
      if (rotateTimer) { clearInterval(rotateTimer); rotateTimer = null; }
    }

    /* ---- dot clicks ---- */
    dots.forEach(function (dot) {
      dot.addEventListener('click', function () {
        goTo(parseInt(dot.getAttribute('data-sp-dot'), 10));
        stopRotation();
        stopProgress();
        startRotation();
        startProgress();
      });
    });

    /* ---- pause on hover / focus ---- */
    modal.addEventListener('mouseenter', function () {
      stopRotation(); stopProgress();
    });
    modal.addEventListener('mouseleave', function () {
      if (total > 1) { startRotation(); startProgress(); }
    });
    modal.addEventListener('focusin',  function () { stopRotation(); stopProgress(); });
    modal.addEventListener('focusout', function () {
      if (total > 1) { startRotation(); startProgress(); }
    });

    /* ---- pause when tab hidden ---- */
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) {
        stopRotation(); stopProgress();
      } else if (modal.classList.contains('is-open') && total > 1) {
        startRotation(); startProgress();
      }
    });

  })();

  /* ---------------------------------------------------------
     Yellow Sponsored Card Rotator
     — Loops all active DB sponsor ads every 15 seconds
     — Same CSS opacity/visibility crossfade as the modal
     — Progress bar fills over 15s to show time remaining
     --------------------------------------------------------- */
  (function () {
    var rotator = document.querySelector('[data-rotator]');
    if (!rotator) return;
    var items   = $$('[data-rotator-item]', rotator);
    var bar     = $('[data-rotator-bar]', rotator);
    var total   = items.length;
    if (total && !rotator.querySelector('.is-current')) items[0].classList.add('is-current');
    var current = 0;
    var timer   = null;
    var ROTATE_MS = parseInt(rotator.getAttribute('data-rotate-ms'), 10) || 15000;
    var reduced   = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    if (total < 2) return; /* only one ad — nothing to rotate */

    /* ---- go to slide N ---- */
    function goTo(index) {
      var next = ((index % total) + total) % total;
      if (next === current) return;

      /* outgoing */
      var leaving = items[current];
      leaving.classList.remove('is-current');
      leaving.classList.add('is-leaving');
      setTimeout(function () { leaving.classList.remove('is-leaving'); }, 540);

      /* incoming */
      current = next;
      items[current].classList.add('is-current');
    }

    /* ---- progress bar ---- */
    function startBar() {
      if (!bar || reduced) return;
      bar.style.transition = 'none';
      bar.style.width = '0%';
      requestAnimationFrame(function () {
        requestAnimationFrame(function () {
          bar.style.transition = 'width ' + ROTATE_MS + 'ms linear';
          bar.style.width = '100%';
        });
      });
    }

    function resetBar() {
      if (!bar) return;
      bar.style.transition = 'none';
      bar.style.width = '0%';
    }

    /* ---- rotation ---- */
    function start() {
      stop();
      timer = setInterval(function () {
        goTo(current + 1);
        resetBar();
        startBar();
      }, ROTATE_MS);
      startBar();
    }

    function stop() {
      if (timer) { clearInterval(timer); timer = null; }
    }

    /* pause on hover, resume on leave */
    rotator.addEventListener('mouseenter', function () { stop(); resetBar(); });
    rotator.addEventListener('mouseleave', function () { start(); });

    /* pause when tab hidden */
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) { stop(); resetBar(); }
      else { start(); }
    });

    /* kick off */
    start();

  })();

})();
