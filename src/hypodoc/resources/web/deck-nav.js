// HypoDoc deck navigation (theme web setting `nav`). Loaded after hypodeck.js, so
// the deck exists as window.Reveal. It adds a floating toolbar (back to the deck
// list, previous / next, page counter, chapter pill, contents, light/dark,
// fullscreen, shortcuts), a progress bar split by chapter, a contents dialog and
// a shortcuts dialog. Settings: window.HypoDeckConfig.nav = { back, backLabel,
// motion } (back: link or null; motion: false keeps the dialogs from sliding in).
//
// Pages are numbered as the slide footers and the PDF: data-index / data-total of
// each content slide; the cover, section pages and the closing page have no
// number and show "—". Chapters open at the level-1 section pages, or, when the
// deck has none, wherever the slides' section (data-section) changes. The cover
// and the closing page belong to no chapter: the contents list the cover above
// the chapters and the closing page after them. Reveal's own indices and #/n
// links are unchanged; its jump box (G, then a number) takes a page number.
(() => {
  const deck = window.Reveal;
  const slidesRoot = document.querySelector('.reveal .slides');
  if (!deck || !slidesRoot || document.querySelector('.deck-toolbar')) return;
  // A theme may dock the toolbar on the slide (--deck-dock-top, see Dock below). A docked toolbar needs the
  // canvas, so narrow screens keep the paged, letterboxed view instead of Reveal's scroll view, where slides
  // would scroll under it. Leaving the scroll view Reveal entered on load rebuilds the slides from their HTML,
  // so the navigation starts once that is done and reads the new slide elements.
  const docked = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--deck-dock-top')) >= 0;
  const boot = () => {
  if (docked) deck.configure({ scrollActivationWidth: 0 });
  const config = (window.HypoDeckConfig && window.HypoDeckConfig.nav) || {};
  const english = (document.documentElement.lang || '').startsWith('en');
  const T = english ? {
    back: 'Slides', backTitle: 'Back to the slide list', prev: 'Previous', next: 'Next', toc: 'Contents',
    theme: 'Light / dark', toDark: 'Switch to dark', toLight: 'Switch to light', full: 'Fullscreen',
    exitFull: 'Exit fullscreen', help: 'Shortcuts', close: 'Close', tocKicker: 'Contents', search: 'Search sections or slides…',
    searchLabel: 'Search sections or slides', empty: 'No matching slide', jump: 'Go to section',
    jumpLabel: title => `Go to section: ${title}`, count: n => `${n} slides`, helpKicker: 'Shortcuts',
    helpTitle: 'Keyboard', page: (p, n) => `Page ${p} of ${n}`, cover: n => `Cover, ${n} pages`,
    keys: ['Previous / next', 'Contents', 'Light / dark', 'Fullscreen', 'First / last', 'Close dialog', 'Shortcuts', 'Go to page'],
    slide: i => `Slide ${i}`,
  } : {
    back: '课件列表', backTitle: '返回课件列表', prev: '上一页', next: '下一页', toc: '目录',
    theme: '切换深浅主题', toDark: '切换到深色主题', toLight: '切换到浅色主题', full: '全屏',
    exitFull: '退出全屏', help: '快捷键', close: '关闭', tocKicker: '目录 · Contents', search: '搜索章节或页面…',
    searchLabel: '搜索章节或页面', empty: '没有匹配的页面', jump: '跳到本节',
    jumpLabel: title => `跳到本节：${title}`, count: n => `${n} 页`, helpKicker: '快捷键 · Shortcuts',
    helpTitle: '键盘操作', page: (p, n) => `第 ${p} 页，共 ${n} 页`, cover: n => `封面，共 ${n} 页`,
    keys: ['翻页', '目录', '深浅主题', '全屏', '首页 / 末页', '关闭弹窗', '快捷键', '跳到某页'],
    slide: i => `第 ${i} 张`,
  };

  const svg = (path, cls = '') => `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${path}</svg>`;
  const ICON = {
    back: svg('<path d="M15 5l-7 7 7 7"/>'),
    toc: svg('<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4.5 6h.01M4.5 12h.01M4.5 18h.01" stroke-width="3"/>'),
    moon: svg('<path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/>', 'i-moon'),
    sun: svg('<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>', 'i-sun'),
    expand: svg('<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>', 'i-expand'),
    shrink: svg('<path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5"/>', 'i-shrink'),
    help: svg('<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6v.3"/><path d="M12 17h.01" stroke-width="3"/>'),
    prev: svg('<path d="M15 5l-7 7 7 7"/>'),
    next: svg('<path d="M9 5l7 7-7 7"/>'),
    close: svg('<path d="M6 6l12 12M18 6L6 18"/>'),
    chevron: svg('<path d="M9 5l7 7-7 7"/>'),
    search: svg('<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>'),
  };
  const el = (tag, cls, html) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (html != null) node.innerHTML = html;
    return node;
  };
  const text = node => node?.textContent.replace(/\s+/g, ' ').trim() || '';
  const pad = (n, width) => String(n).padStart(width, '0');

  // ---- Pages and chapters ----------------------------------------------------
  const slides = deck.getSlides();
  const total = slides.length;
  const pageOf = slide => Number(slide?.dataset.index) || 0;
  const pages = Number(slides.find(slide => slide.dataset.total)?.dataset.total) || 0;
  const width = String(pages).length;
  const pageLabel = index => String(pageOf(slides[index]) || '—');
  const kindOf = slide => {
    const kind = slide.dataset.kind;
    if (kind === 'cover' || slide.classList.contains('hypo-cover')) return 'cover';
    if (kind === 'closing') return 'closing';
    if (kind === 'section') return (slide.dataset.level || '1') === '1' ? 'divider' : 'subdivider';
    return 'slide';
  };
  const deckTitle = text(document.querySelector('.hypo-cover h1')) || document.title;
  const hasDividers = slides.some(slide => kindOf(slide) === 'divider');
  const chapters = [];
  const entries = slides.map((slide, index) => {
    const kind = kindOf(slide);
    const section = (slide.dataset.section || '').trim();
    let chapter = chapters[chapters.length - 1] || null;
    if (kind === 'divider') {
      chapter = { title: text(slide.querySelector('h2')), number: slide.dataset.sectionIndex || '', start: index, slides: [] };
      chapters.push(chapter);
    } else if (!hasDividers && kind === 'slide' && section && section !== chapter?.title) {
      chapter = { title: section, number: '', start: index, slides: [] };
      chapters.push(chapter);
    }
    if (kind === 'cover' || kind === 'closing') chapter = null;
    const title = kind === 'cover' ? deckTitle : kind === 'divider' ? chapter.title
      : text(slide.querySelector(':scope > header h2, .hypo-divider-text h2, :scope > h2')) || T.slide(index + 1);
    const entry = { index, slide, kind, title, chapter };
    if (chapter && kind !== 'divider') chapter.slides.push(entry);
    return entry;
  });
  chapters.forEach((chapter, i) => { chapter.number = pad(chapter.number || i + 1, 2); });
  const firstChapter = chapters[0]?.start ?? total;
  // Progress segments cover every slide: the cover joins the first chapter, the closing page the last.
  const segments = chapters.length ? chapters.map((chapter, i) => ({
    chapter, start: i === 0 ? 0 : chapter.start, end: (chapters[i + 1]?.start ?? total) - 1,
  })) : [{ chapter: null, start: 0, end: total - 1 }];
  const segmentOf = index => segments.find(s => index >= s.start && index <= s.end) || segments[0];
  const describe = entry => ({
    where: entry.chapter ? `${entry.chapter.number} · ${entry.chapter.title}` : '',
    title: entry.kind === 'divider' ? '' : entry.title,
    page: `${pageLabel(entry.index)} / ${pages}`,
  });

  const current = () => Math.max(0, slides.indexOf(deck.getCurrentSlide()));
  const go = index => {
    const target = slides[Math.min(Math.max(index, 0), total - 1)];
    if (!target) return;
    const { h, v } = deck.getIndices(target);
    deck.slide(h, v);
  };

  // ---- Toolbar -------------------------------------------------------------
  const toolbar = el('nav', 'deck-toolbar');
  toolbar.setAttribute('aria-label', 'Deck navigation');
  const tool = (cls, label, html, key) => {
    const button = el('button', `deck-tool ${cls}`, html);
    button.type = 'button';
    button.setAttribute('aria-label', label);
    button.title = key ? `${label} (${key})` : label;
    return button;
  };
  const prevBtn = tool('deck-step-btn deck-prev', T.prev, ICON.prev, '←');
  const counter = el('span', 'deck-counter');
  counter.setAttribute('aria-live', 'polite');
  const nextBtn = tool('deck-step-btn deck-next', T.next, ICON.next, '→');
  const sectionPill = tool('deck-section-pill', T.toc, '<span></span>');
  const tocBtn = tool('deck-toc-toggle', T.toc, ICON.toc, 'T');
  const themeBtn = tool('deck-theme', T.theme, ICON.moon + ICON.sun, 'L');
  const fullBtn = tool('deck-fullscreen', T.full, ICON.expand + ICON.shrink, 'F');
  const helpBtn = tool('deck-help-toggle', T.help, ICON.help, '?');
  tocBtn.setAttribute('aria-haspopup', 'dialog');
  helpBtn.setAttribute('aria-haspopup', 'dialog');
  sectionPill.setAttribute('aria-haspopup', 'dialog');
  sectionPill.hidden = !chapters.length;
  if (config.back) {
    const back = el('a', 'deck-tool deck-back', `${ICON.back}<span class="deck-back-label"></span>`);
    back.querySelector('span').textContent = config.backLabel || T.back;
    back.href = config.back;
    back.title = T.backTitle;
    toolbar.append(back, el('span', 'deck-sep'));
  }
  toolbar.append(prevBtn, counter, nextBtn, sectionPill, el('span', 'deck-sep'), tocBtn, themeBtn, fullBtn, helpBtn);

  // ---- Progress bar --------------------------------------------------------
  const progress = el('div', 'deck-progress');
  progress.setAttribute('role', 'navigation');
  progress.setAttribute('aria-label', 'Chapter progress');
  const track = el('div', 'deck-progress-track');
  const segEls = segments.map(seg => {
    const node = el('div', 'deck-progress-seg', '<i></i>');
    node.style.flexGrow = String(seg.end - seg.start + 1);
    track.append(node);
    return node;
  });
  progress.append(track);
  const tip = el('div', 'deck-progress-tip');
  tip.setAttribute('aria-hidden', 'true');

  const indexAt = clientX => {
    const rects = segEls.map(node => node.getBoundingClientRect());
    let i = rects.findIndex(r => clientX < r.right + 1.5);
    if (i < 0) i = rects.length - 1;
    const r = rects[i];
    const seg = segments[i];
    const fraction = Math.min(Math.max((clientX - r.left) / Math.max(r.width, 1), 0), 0.9999);
    return { seg: i, index: seg.start + Math.floor(fraction * (seg.end - seg.start + 1)) };
  };
  let hoverSeg = -1;
  const showTip = clientX => {
    const { seg, index } = indexAt(clientX);
    const info = describe(entries[index]);
    const where = el('b');
    where.textContent = info.where;
    const page = el('span');
    page.textContent = `(${info.page})`;
    const label = [info.where && info.title ? ' › ' : '', info.title, ' '].join('');
    tip.replaceChildren(...(info.where ? [where] : []), label, page);
    const half = tip.offsetWidth / 2 + 8;
    tip.style.left = `${Math.min(Math.max(clientX, half), innerWidth - half)}px`;
    tip.classList.add('is-visible');
    if (hoverSeg !== seg) { segEls[hoverSeg]?.classList.remove('is-hover'); segEls[seg].classList.add('is-hover'); hoverSeg = seg; }
    return index;
  };
  const hideTip = () => { tip.classList.remove('is-visible'); segEls[hoverSeg]?.classList.remove('is-hover'); hoverSeg = -1; };
  progress.addEventListener('pointermove', event => showTip(event.clientX));
  progress.addEventListener('pointerdown', event => showTip(event.clientX));
  progress.addEventListener('pointerleave', hideTip);
  progress.addEventListener('click', event => { go(indexAt(event.clientX).index); if (event.pointerType !== 'mouse') hideTip(); });

  // ---- Dialogs -------------------------------------------------------------
  let opener = null;
  const openDialogs = () => [toc, help].filter(d => d.open);
  const openDialog = (dialog, from) => {
    openDialogs().forEach(d => d !== dialog && d.close());
    if (dialog.open) return;
    opener = from || document.activeElement;
    deck.configure({ keyboard: false });
    document.body.classList.add('deck-dialog-open');
    dialog.showModal();
  };
  const onDialogClose = () => {
    if (openDialogs().length) return;
    deck.configure({ keyboard: true });
    document.body.classList.remove('deck-dialog-open');
    if (opener && opener.isConnected && opener !== document.body) opener.focus({ preventScroll: true });
    opener = null;
  };
  const makeDialog = (cls, kicker, heading, id) => {
    const dialog = el('dialog', `deck-dialog ${cls}`);
    dialog.setAttribute('aria-labelledby', id);
    const head = el('div', 'deck-dialog-head');
    const titles = el('div');
    const small = el('small');
    small.textContent = kicker;
    const h2 = el('h2');
    h2.id = id;
    h2.textContent = heading;
    titles.append(small, h2);
    const close = el('button', 'deck-close', ICON.close);
    close.type = 'button';
    close.setAttribute('aria-label', T.close);
    close.addEventListener('click', () => dialog.close());
    head.append(titles, close);
    dialog.append(head);
    dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close(); });
    dialog.addEventListener('close', onDialogClose);
    return dialog;
  };

  // Contents: collapsible chapters, live search, jump on click.
  const toc = makeDialog('deck-toc', T.tocKicker, deckTitle, 'deck-toc-title');
  const searchBox = el('label', 'deck-toc-search', ICON.search);
  const search = el('input');
  search.type = 'search';
  search.placeholder = T.search;
  search.setAttribute('aria-label', T.searchLabel);
  search.autocomplete = 'off';
  search.spellcheck = false;
  searchBox.append(search);
  const list = el('div', 'deck-toc-list');
  const empty = el('p', 'deck-toc-empty');
  empty.textContent = T.empty;
  empty.hidden = true;
  toc.append(searchBox, list);

  const itemFor = entry => {
    const item = el('button', 'deck-toc-item');
    item.type = 'button';
    const number = el('span');
    number.textContent = pageLabel(entry.index);
    const name = el('span');
    name.textContent = entry.title;
    item.append(number, name);
    item.addEventListener('click', () => { toc.close(); go(entry.index); });
    entry.item = item;
    return item;
  };
  const tocItems = [];
  const block = (entriesOf, cls) => {
    if (!entriesOf.length) return;
    const ul = el('ul', `deck-toc-slides deck-toc-cover ${cls}`);
    entriesOf.forEach(entry => { const li = el('li'); li.append(itemFor(entry)); ul.append(li); tocItems.push(entry); });
    list.append(ul);
  };
  block(entries.filter(e => !e.chapter && e.index < firstChapter), 'deck-toc-lead');
  const groups = chapters.map((chapter, i) => {
    const wrap = el('section', 'deck-toc-chapter');
    const head = el('div', 'deck-toc-chapter-head');
    const toggle = el('button', 'deck-toc-chapter-toggle', ICON.chevron);
    toggle.type = 'button';
    const num = el('span', 'deck-toc-num');
    num.textContent = chapter.number;
    const name = el('span', 'deck-toc-title');
    name.textContent = chapter.title;
    const count = el('span', 'deck-toc-count');
    count.textContent = String(chapter.slides.length);
    count.title = T.count(chapter.slides.length);
    toggle.append(num, name, count);
    const jump = el('button', 'deck-toc-jump');
    jump.type = 'button';
    jump.textContent = T.jump;
    jump.setAttribute('aria-label', T.jumpLabel(chapter.title));
    jump.addEventListener('click', () => { toc.close(); go(chapter.start); });
    head.append(toggle, jump);
    const ul = el('ul', 'deck-toc-slides');
    ul.id = `deck-toc-chapter-${i}`;
    toggle.setAttribute('aria-controls', ul.id);
    chapter.slides.forEach(entry => { const li = el('li'); li.append(itemFor(entry)); ul.append(li); tocItems.push(entry); });
    wrap.append(head, ul);
    list.append(wrap);
    const group = { chapter, wrap, toggle, ul, open: false };
    toggle.addEventListener('click', () => setOpen(group, !group.open));
    return group;
  });
  block(entries.filter(e => !e.chapter && e.index >= firstChapter), 'deck-toc-trail');
  list.append(empty);
  const setOpen = (group, open) => {
    group.open = open;
    group.toggle.setAttribute('aria-expanded', String(open));
    group.ul.hidden = !open;
  };
  const activeChapter = () => entries[current()]?.chapter || null;
  const resetGroups = () => {
    const active = activeChapter();
    groups.forEach(g => {
      g.wrap.hidden = false;
      g.wrap.classList.toggle('is-active', g.chapter === active);
      g.ul.querySelectorAll('li').forEach(li => { li.hidden = false; });
      setOpen(g, g.chapter === active);
    });
    list.querySelectorAll('.deck-toc-cover li').forEach(li => { li.hidden = false; });
    empty.hidden = true;
  };
  const filter = () => {
    const q = search.value.trim().toLowerCase();
    if (!q) { resetGroups(); return; }
    let hits = 0;
    list.querySelectorAll('.deck-toc-cover li').forEach(li => { li.hidden = !li.textContent.toLowerCase().includes(q); hits += !li.hidden; });
    groups.forEach(g => {
      const chapterHit = `${g.chapter.number} ${g.chapter.title}`.toLowerCase().includes(q);
      let shown = 0;
      g.ul.querySelectorAll('li').forEach(li => {
        li.hidden = !chapterHit && !li.textContent.toLowerCase().includes(q);
        shown += !li.hidden;
      });
      g.wrap.hidden = !chapterHit && !shown;
      if (!g.wrap.hidden) { hits += 1; setOpen(g, shown > 0); }
    });
    empty.hidden = hits > 0;
  };
  search.addEventListener('input', filter);
  const visibleItems = () => [...list.querySelectorAll('.deck-toc-item')].filter(item => item.offsetParent !== null);
  search.addEventListener('keydown', event => {
    if (event.key === 'Enter') { event.preventDefault(); visibleItems()[0]?.click(); }
    if (event.key === 'ArrowDown') { event.preventDefault(); visibleItems()[0]?.focus(); }
  });
  list.addEventListener('keydown', event => {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    const focusable = [search, ...[...list.querySelectorAll('.deck-toc-chapter-toggle, .deck-toc-item')].filter(n => n.offsetParent !== null)];
    const at = focusable.indexOf(document.activeElement);
    if (at < 0) return;
    event.preventDefault();
    focusable[Math.min(Math.max(at + (event.key === 'ArrowDown' ? 1 : -1), 0), focusable.length - 1)].focus();
  });
  const openToc = from => {
    search.value = '';
    resetGroups();
    const now = current();
    tocItems.forEach(entry => {
      if (entry.index === now) entry.item.setAttribute('aria-current', 'page');
      else entry.item.removeAttribute('aria-current');
    });
    openDialog(toc, from);
    const target = entries[now]?.item || groups.find(g => g.chapter === activeChapter())?.toggle;
    if (target && matchMedia('(pointer:fine)').matches) target.focus({ preventScroll: true });
    else search.blur();
    target?.scrollIntoView({ block: 'center' });
  };
  const toggleToc = from => (toc.open ? toc.close() : openToc(from));

  // Shortcuts dialog.
  const help = makeDialog('deck-help', T.helpKicker, T.helpTitle, 'deck-help-title');
  const rows = [[['←', '→', 'Space'], T.keys[0]], [['T', 'M'], T.keys[1]], [['L'], T.keys[2]], [['F'], T.keys[3]],
    [['Home', 'End'], T.keys[4]], [['G'], T.keys[7]], [['Esc'], T.keys[5]], [['?'], T.keys[6]]];
  const dl = el('dl');
  rows.forEach(([keys, label]) => {
    const dt = el('dt');
    keys.forEach(key => { const kbd = el('kbd'); kbd.textContent = key; dt.append(kbd); });
    const dd = el('dd');
    dd.textContent = label;
    dl.append(dt, dd);
  });
  help.append(dl);
  const toggleHelp = from => (help.open ? help.close() : openDialog(help, from));

  // ---- Theme and fullscreen ------------------------------------------------
  // HypoDoc's palette toggle owns setTheme (widgets, logos, palette images), so
  // the toolbar clicks it rather than switching the palette itself.
  const palette = document.querySelector('.hypo-palette-toggle');
  const toggleTheme = () => palette?.click();
  const syncTheme = () => {
    const light = document.documentElement.dataset.theme === 'light';
    themeBtn.setAttribute('aria-pressed', String(light));
    const label = light ? T.toDark : T.toLight;
    themeBtn.setAttribute('aria-label', label);
    themeBtn.title = `${label} (L)`;
  };
  themeBtn.hidden = !palette;
  new MutationObserver(syncTheme).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

  const root = document.documentElement;
  const fsElement = () => document.fullscreenElement || document.webkitFullscreenElement;
  const canFullscreen = !!(document.fullscreenEnabled || document.webkitFullscreenEnabled);
  const toggleFullscreen = () => {
    if (fsElement()) (document.exitFullscreen || document.webkitExitFullscreen).call(document);
    else (root.requestFullscreen || root.webkitRequestFullscreen)?.call(root)?.catch?.(() => {});
  };
  const syncFullscreen = () => {
    const on = !!fsElement();
    fullBtn.setAttribute('aria-pressed', String(on));
    const label = on ? T.exitFull : T.full;
    fullBtn.setAttribute('aria-label', label);
    fullBtn.title = `${label} (F)`;
  };
  fullBtn.hidden = !canFullscreen;
  document.addEventListener('fullscreenchange', syncFullscreen);
  document.addEventListener('webkitfullscreenchange', syncFullscreen);

  // ---- Wiring --------------------------------------------------------------
  prevBtn.addEventListener('click', () => deck.prev());
  nextBtn.addEventListener('click', () => deck.next());
  tocBtn.addEventListener('click', () => toggleToc(tocBtn));
  sectionPill.addEventListener('click', () => toggleToc(sectionPill));
  themeBtn.addEventListener('click', toggleTheme);
  fullBtn.addEventListener('click', toggleFullscreen);
  helpBtn.addEventListener('click', () => toggleHelp(helpBtn));

  // Capture phase on window runs before Reveal's document listener, so L, F
  // and ? do not also move to the next slide, go fullscreen twice or open
  // Reveal's own help overlay.
  const typing = event => {
    const target = event.composedPath?.()[0] || event.target;
    return target instanceof Element && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));
  };
  window.addEventListener('keydown', event => {
    if (event.defaultPrevented || event.repeat || event.isComposing || event.ctrlKey || event.metaKey || event.altKey || typing(event)) return;
    const key = event.key;
    const dialogOpen = openDialogs().length > 0;
    let action = null;
    if (key === '?') action = () => toggleHelp(helpBtn);
    else if (event.shiftKey) return;
    else if (key === 't' || key === 'T' || key === 'm' || key === 'M') action = () => toggleToc(tocBtn);
    else if (!dialogOpen && (key === 'l' || key === 'L') && palette) action = toggleTheme;
    else if (!dialogOpen && (key === 'f' || key === 'F') && canFullscreen) action = toggleFullscreen;
    if (!action) return;
    event.preventDefault();
    event.stopPropagation();
    action();
  }, true);

  // Reveal's jump-to-slide box (G): a number is a page as numbered above. Window
  // capture runs before the box's own listeners; other text (a slide id) still
  // goes to Reveal.
  const jumpPage = event => {
    const box = event.target;
    const value = box instanceof HTMLInputElement && box.classList.contains('jump-to-slide-input') ? box.value.trim() : '';
    return /^\d+$/.test(value) ? slides.findIndex(slide => pageOf(slide) === Number(value)) : null;
  };
  let jumpTimer;
  window.addEventListener('input', event => {
    const index = jumpPage(event);
    if (index === null) return;
    event.stopPropagation();
    clearTimeout(jumpTimer);
    if (index >= 0) jumpTimer = setTimeout(() => go(index), 200);
  }, true);
  window.addEventListener('keydown', event => {
    const index = event.key === 'Enter' ? jumpPage(event) : null;
    if (index === null) return;
    event.preventDefault();
    event.stopPropagation();
    clearTimeout(jumpTimer);
    if (index >= 0) go(index);
    event.target.blur();
  }, true);

  // ---- Sync ----------------------------------------------------------------
  const sync = () => {
    const now = current();
    const entry = entries[now];
    const page = pageOf(slides[now]);
    counter.innerHTML = `<b>${page ? pad(page, width) : '—'}</b> / ${pages}`;
    counter.setAttribute('aria-label', page ? T.page(page, pages) : T.cover(pages));
    const chapter = entry?.chapter;
    sectionPill.firstChild.textContent = chapter ? `${chapter.number} · ${chapter.title}` : T.toc;
    sectionPill.title = chapter ? `${chapter.title} · ${T.toc} (T)` : `${T.toc} (T)`;
    const seg = segments.indexOf(segmentOf(now));
    segments.forEach((s, i) => {
      const fill = i < seg ? 1 : i > seg ? 0 : (now - s.start + 1) / (s.end - s.start + 1);
      segEls[i].style.setProperty('--fill', String(fill));
      segEls[i].classList.toggle('is-current', i === seg);
    });
    progress.setAttribute('aria-valuenow', String(now + 1));
    // In scroll view (narrow screens) availableRoutes() reports nothing, so
    // decide from the slide position and remaining fragments instead.
    const fragments = deck.availableFragments();
    prevBtn.disabled = now === 0 && !fragments.prev;
    nextBtn.disabled = now === total - 1 && !fragments.next;
    dock();
  };

  // ---- Dock ----------------------------------------------------------------
  // A theme may name a strip of the slide canvas the toolbar sits in, in canvas pixels from the top
  // (--deck-dock-top / --deck-dock-bottom; tech: below the footline). The toolbar then follows the slide:
  // in the letterbox below the canvas when that has room for it at full size, otherwise in the strip,
  // scaled down to its height. Either way it never covers the slide's text, whatever the screen size.
  const dock = () => {
    const css = getComputedStyle(document.documentElement);
    const top = parseFloat(css.getPropertyValue('--deck-dock-top'));
    const bottom = parseFloat(css.getPropertyValue('--deck-dock-bottom'));
    if (!(top < bottom)) return;
    const box = slidesRoot.getBoundingClientRect();
    const scale = box.height / (deck.getConfig().height || 1080);
    const w = toolbar.offsetWidth, h = toolbar.offsetHeight;
    if (!w || !h) return;
    const gap = window.innerHeight - box.bottom;
    let s, y;
    if (gap >= h + 12) {
      s = 1; y = box.bottom + (gap - h) / 2;
    } else {
      const room = (bottom - top) * scale;
      s = Math.min(1, room / h); y = box.top + top * scale + (room - h * s) / 2;
    }
    s = Math.min(s, (window.innerWidth - 16) / w);
    Object.assign(toolbar.style, { top: `${y}px`, bottom: 'auto', left: '50%', right: 'auto',
      transformOrigin: '50% 0', transform: `translateX(-50%) scale(${s})` });
  };
  deck.on('resize', dock);
  window.addEventListener('resize', dock);
  if (document.fonts) document.fonts.ready.then(dock);
  ['slidechanged', 'fragmentshown', 'fragmenthidden'].forEach(name => deck.on(name, sync));

  document.body.append(toolbar, progress, tip, toc, help);
  document.body.classList.add('deck-nav-ready');
  if (config.motion === false) document.body.classList.add('deck-nav-still');
  syncTheme();
  syncFullscreen();
  dock();
  if (deck.isReady()) sync();
  else deck.on('ready', sync);
  };
  // Reveal enters the scroll view while it initialises; with the width at 0 it never enters it again.
  if (!docked || deck.isReady()) boot();
  else deck.on('ready', boot);
})();
