(function () {
  'use strict';

  var themeBtns = document.querySelectorAll('#themeToggle');
  function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem('tp-theme', theme);
  }
  themeBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      var next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
      setTheme(next);
    });
  });

  var burger = document.getElementById('sidebarToggle');
  var sidebar = document.getElementById('sidebar');
  if (burger && sidebar) {
    burger.addEventListener('click', function () {
      sidebar.classList.toggle('open');
    });
    document.addEventListener('click', function (e) {
      if (sidebar.classList.contains('open') &&
          !sidebar.contains(e.target) && !burger.contains(e.target)) {
        sidebar.classList.remove('open');
      }
    });
  }

  var toasts = document.querySelectorAll('.toast[data-autohide]');
  toasts.forEach(function (toast) {
    toast.addEventListener('click', function () { toast.remove(); });
    setTimeout(function () {
      toast.style.transition = 'opacity .4s ease, transform .4s ease';
      toast.style.opacity = '0';
      toast.style.transform = 'translateX(24px)';
      setTimeout(function () { toast.remove(); }, 400);
    }, 4200);
  });

  var overlay = document.getElementById('confirmModal');
  var confirmText = document.getElementById('confirmText');
  var confirmYes = document.getElementById('confirmYes');
  var confirmCancel = document.getElementById('confirmCancel');
  var pendingForm = null;

  function closeConfirm() {
    overlay.classList.remove('open');
    pendingForm = null;
  }

  document.querySelectorAll('form[data-confirm]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      pendingForm = form;
      confirmText.textContent = form.dataset.confirm;
      overlay.classList.add('open');
    });
  });

  if (overlay) {
    confirmYes.addEventListener('click', function () {
      if (pendingForm) pendingForm.submit();
      closeConfirm();
    });
    confirmCancel.addEventListener('click', closeConfirm);
    overlay.addEventListener('click', function (e) {
      if (e.target === overlay) closeConfirm();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && overlay.classList.contains('open')) closeConfirm();
    });
  }

  var counters = document.querySelectorAll('[data-countup]');
  function animateCounter(el) {
    var target = parseInt(el.dataset.countup, 10) || 0;
    var duration = 900;
    var start = null;
    function step(ts) {
      if (!start) start = ts;
      var progress = Math.min((ts - start) / duration, 1);
      var eased = 1 - Math.pow(1 - progress, 3);
      el.textContent = String(Math.round(target * eased));
      if (progress < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }
  if ('IntersectionObserver' in window && counters.length) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          animateCounter(entry.target);
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.4 });
    counters.forEach(function (el) { observer.observe(el); });
  } else {
    counters.forEach(function (el) { el.textContent = el.dataset.countup; });
  }

  var orderForm = document.getElementById('orderForm');
  if (orderForm) {
    var tariff = parseFloat(orderForm.dataset.tariff) || 0;
    var fee = parseFloat(orderForm.dataset.fee) || 0;
    var distance = document.getElementById('distance_km');
    var weight = document.getElementById('weight_kg');
    var preview = document.getElementById('pricePreview');

    function updatePrice() {
      var d = parseFloat(distance.value.replace(',', '.')) || 0;
      var w = parseFloat(weight.value.replace(',', '.')) || 0;
      if (d > 0 && w > 0) {
        var price = Math.round((w * d * tariff + fee) * 100) / 100;
        preview.textContent = price.toLocaleString('ru-RU', { maximumFractionDigits: 2 }) + ' ₽';
      } else {
        preview.textContent = '—';
      }
    }
    distance.addEventListener('input', updatePrice);
    weight.addEventListener('input', updatePrice);
    updatePrice();
  }
})();
