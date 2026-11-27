/* HypoDoc deck runtime: a small, theme-neutral API for external widgets.
   window.HypoDeck exposes the Reveal deck, the current palette and helpers.
   Events (dispatched on each .hypo-widget host and its custom element):
     hypo:enter / hypo:leave  when a slide becomes current / stops being so
     hypo:theme               when the light/dark palette changes
   Legacy aliases slideenter / slideleave are dispatched as well. */
(function () {
  var config = window.HypoDeckConfig || {};
  var deck = new Reveal({
    width: config.width || 1920, height: config.height || 1080, margin: 0, hash: true, center: false,
    transition: 'fade', backgroundTransition: 'fade', controls: true, progress: true, slideNumber: false
  });
  window.Reveal = deck;
  var root = document.documentElement;
  function hosts(scope) { return Array.prototype.slice.call((scope || document).querySelectorAll('.hypo-widget')); }
  function targets(host) {
    var list = [host];
    var element = host.firstElementChild;
    if (element && !element.classList.contains('hypo-widget-fallback')) list.push(element);
    return list;
  }
  function emit(host, name, detail) {
    targets(host).forEach(function (target) {
      target.dispatchEvent(new CustomEvent(name, { detail: detail, bubbles: false }));
    });
  }
  function palette() { return root.getAttribute('data-theme') || 'light'; }
  function setPalette(value) {
    root.setAttribute('data-theme', value);
    var toggle = document.querySelector('.hypo-palette-toggle');
    if (toggle) toggle.setAttribute('aria-pressed', String(value === 'dark'));
    document.querySelectorAll('[data-logo-dark]').forEach(function (image) {
      image.src = value === 'dark' ? image.dataset.logoDark : image.dataset.logoLight;
    });
    hosts().forEach(function (host) {
      targets(host).forEach(function (t) { if (t !== host) t.setAttribute('theme', value); });
      emit(host, 'hypo:theme', { theme: value });
    });
    document.dispatchEvent(new CustomEvent('hypo:theme', { detail: { theme: value } }));
  }
  var current = null;
  function activate() {
    var slide = deck.getCurrentSlide();
    if (current && current !== slide) hosts(current).forEach(function (host) {
      emit(host, 'hypo:leave', {}); emit(host, 'slideleave', {});
    });
    if (slide && current !== slide) hosts(slide).forEach(function (host) {
      emit(host, 'hypo:enter', { index: Number(slide.dataset.index || 0) });
      emit(host, 'slideenter', {});
    });
    current = slide;
  }
  function fit() {
    var slide = deck.getCurrentSlide();
    if (!slide || slide.dataset.fit === 'false') return;
    var body = slide.querySelector('.hypo-slide-body');
    var content = body && body.querySelector('.hypo-slide-content');
    if (!content || content.querySelector('.hypo-widget')) return;
    content.style.transform = 'none';
    var scale = Math.min(1, body.clientWidth / content.scrollWidth, body.clientHeight / content.scrollHeight);
    content.style.transform = 'scale(' + scale + ')';
  }
  function upgradeWidgets() {
    var prefix = config.widgetPrefix || '';
    if (!prefix || !window.customElements) return;
    hosts().forEach(function (host) {
      var name = prefix + host.dataset.widget;
      customElements.whenDefined(name).then(function () {
        var element = host.querySelector(name);
        var fallback = host.querySelector('.hypo-widget-fallback');
        if (element) element.hidden = false;
        if (fallback) fallback.hidden = true;
      });
    });
  }
  function typeset() {
    if (window.renderMathInElement) {
      window.renderMathInElement(document.body, {
        delimiters: [{ left: '\\[', right: '\\]', display: true }, { left: '\\(', right: '\\)', display: false }],
        throwOnError: false
      });
    }
  }
  window.HypoDeck = {
    reveal: deck, get theme() { return palette(); }, setTheme: setPalette,
    widgets: hosts, emit: emit, fit: fit
  };
  deck.initialize().then(function () {
    typeset();
    setPalette(config.palette || palette());
    upgradeWidgets();
    activate(); fit();
  });
  deck.on('slidechanged', function () { activate(); fit(); });
  window.addEventListener('resize', fit);
  if (document.fonts) document.fonts.ready.then(fit);
  var toggle = document.querySelector('.hypo-palette-toggle');
  if (toggle) toggle.addEventListener('click', function () { setPalette(palette() === 'dark' ? 'light' : 'dark'); });
})();
