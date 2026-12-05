// Type of the tech browser decks, as the PDF sets it.
//
// Optical sizes. XeTeX picks each Latin Modern face by the size it is set at, from the size ranges the fonts
// carry: Sans Regular 8 below 8.5 pt, 9 below 9.5 pt, 10 below 11 pt, 12 below 14 pt, then 17; Mono 8, 9 and
// 10 likewise, then 12; Sans Bold has a single size, 10. fonts/fonts.css (hypodoc web-fonts) declares one family
// per size and the stacks --hypo-font-sans-N and --hypo-font-mono-N; every element that sets text in Latin
// Modern gets the stack of its size here, before the first paint. Sizes are canvas pixels, 1 pt = 12 x 25.4 / 72.
//
// Line breaks, the web side of the PDF's \raggedright. A paragraph, list item or table cell that wraps does
// not end on a line shorter than 5 em (one or two CJK characters and a punctuation mark, a lone short word):
// the characters before such a line are kept with it in a nowrap span, so the line breaks earlier. A table
// cell is set on one line when its text is short (up to 8 em) or would fit its column with the shrink TeX
// allows (full-width punctuation half an em, a space a ninth of an em), as long as the other columns have room
// to give. Inline code never wraps (tech.css). Lines can only be measured on a laid-out slide: each slide is
// handled the first time it is displayed, once the web fonts have loaded. Reveal lays every slide out on its
// fixed canvas, so the breaks do not depend on the window size.
(() => {
  const deck = window.Reveal;
  if (!deck) return;

  // ---- Optical sizes ----
  const PT = 12 * 25.4 / 72;
  const SANS = [[8.5, 8], [9.5, 9], [11, 10], [14, 12], [Infinity, 17]];
  const MONO = [[8.5, 8], [9.5, 9], [11, 10], [Infinity, 12]];
  const sizeOf = (ranges, pt) => ranges.find(([below]) => pt < below)[1];
  const opticalSizes = () => {
    const faces = new Set();
    const walker = document.createTreeWalker(document.querySelector('.reveal .slides'), NodeFilter.SHOW_TEXT);
    const seen = new Set();
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const element = node.parentElement;
      if (!node.data.trim() || seen.has(element) || element.closest('.katex, svg, script, style')) continue;
      seen.add(element);
      const css = getComputedStyle(element);
      const mono = /LM Mono|Latin Modern Mono/.test(css.fontFamily);
      if (!mono && !/LM Sans|Latin Modern Sans/.test(css.fontFamily)) continue;
      const size = sizeOf(mono ? MONO : SANS, parseFloat(css.fontSize) / PT);
      const kind = mono ? 'mono' : 'sans';
      element.style.fontFamily = `var(--hypo-font-${kind}-${size},var(--tech-${kind}))`;
      faces.add(`${kind} ${size} ${css.fontWeight >= 600 ? 700 : 400}`);
    }
    // ask for every face in use now, so a slide shown later never waits for one or swaps one in
    if (!document.fonts) return;
    const root = getComputedStyle(document.documentElement);
    for (const face of faces) {
      const [kind, size, weight] = face.split(' ');
      const family = root.getPropertyValue(`--hypo-font-${kind}-${size}`).trim();
      if (family) document.fonts.load(`${weight} 16px ${family}`, 'A中');
    }
  };
  opticalSizes();

  // ---- Line breaks ----
  const MIN_EM = 5;
  const SHORT_EM = 8;
  // what TeX may take from a line to fit it: xeCJK's full-width punctuation shrinks by up to half an em, an
  // interword space by its shrink, a ninth of an em in Latin Modern Sans
  const PUNCT = /[、，。：；！？（）【】《》「」『』“”‘’]/g;
  const WORD = /[A-Za-z0-9_]/;
  const SKIP = 'pre, svg, script, style, .katex-mathml';
  const done = new WeakSet();     // slides handled
  const settled = new WeakSet();  // blocks whose end is kept together (or cannot be)

  const isBlock = (el) => !/^(inline|contents|ruby)/.test(getComputedStyle(el).display);
  const blockOf = (node) => {
    let el = node.parentElement;
    while (el && !isBlock(el)) el = el.parentElement;
    return el;
  };
  // CSS pixels of the slide canvas per pixel of the window (Reveal scales the canvas)
  const scale = (el) => el.getBoundingClientRect().width / el.offsetWidth || 1;
  const emOf = (block) => parseFloat(getComputedStyle(block).fontSize) * scale(block);

  // Units of each block in reading order: one per character, one per line of an inline formula.
  const units = (content) => {
    const blocks = new Map();
    const walker = document.createTreeWalker(content, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
      acceptNode(node) {
        if (node.nodeType === 1) {
          if (node.matches(SKIP)) return NodeFilter.FILTER_REJECT;
          return node.matches('.katex') ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP;
        }
        return node.parentElement.closest('.katex') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
      },
    });
    const range = document.createRange();
    for (let node; (node = walker.nextNode());) {
      const block = blockOf(node);
      if (!block || getComputedStyle(block).whiteSpace.startsWith('nowrap')) continue;
      if (!blocks.has(block)) blocks.set(block, []);
      const list = blocks.get(block);
      if (node.nodeType === 1) {  // a formula that wraps gives one unit per line it is on
        for (const rect of node.getClientRects()) if (rect.width > 0) list.push({ node, atom: true, rect });
        continue;
      }
      const text = node.data;
      for (let i = 0; i < text.length;) {
        const size = text.codePointAt(i) > 0xffff ? 2 : 1;
        const ch = text.slice(i, i + size);
        if (!/\s/.test(ch)) {
          range.setStart(node, i);
          range.setEnd(node, i + size);
          const rect = range.getClientRects()[0];
          if (rect) list.push({ node, offset: i, size, ch, rect });
        }
        i += size;
      }
    }
    return blocks;
  };

  // Index of the first unit on the last line, and the number of lines: a unit starts a new line when it sits
  // lower than, and left of, the one before it.
  const lastLine = (list) => {
    let start = 0;
    let lines = 1;
    for (let i = 1; i < list.length; i++) {
      const before = list[i - 1].rect, rect = list[i].rect;
      if (rect.top > before.top + before.height / 2 && rect.left < before.right - 1) {
        start = i;
        lines++;
      }
    }
    return { start, lines };
  };

  // The width the renderer gave a cell's column (the PDF's), in window pixels: the browser may have narrowed
  // it already, to give a cell kept on one line in another column its room.
  const columnWidth = (cell) => {
    const table = cell.closest('table');
    const col = table.querySelectorAll(':scope > colgroup > col')[cell.cellIndex];
    if (!col || !col.style.width || cell.colSpan > 1) return 0;
    const probe = document.createElement('div');
    probe.style.cssText = `position:absolute;visibility:hidden;width:${col.style.width}`;
    probe.style.setProperty('--hypo-table-colsep', getComputedStyle(table).getPropertyValue('--hypo-table-colsep'));
    table.parentElement.append(probe);
    const width = probe.getBoundingClientRect().width;
    probe.remove();
    return width;
  };

  // A table cell that wraps is set on one line when its text is short or would fit its column with TeX's
  // shrink (give or take a twentieth of an em: the web faces' advances are rounded): its column takes the room
  // from the others (tables are laid out automatically, from the renderer's column widths) and the table may
  // grow to the width of the line, but no further.
  const keepShortCell = (block, list) => {
    if (!block.matches('td, th') || lastLine(list).lines < 2) return;
    const em = emOf(block);
    const text = block.textContent.trim();
    const spaces = (text.match(/\s+/g) || []).length;
    const natural = list.reduce((sum, u) => sum + u.rect.width, 0) + spaces * em / 3;
    const css = getComputedStyle(block);
    const padding = (parseFloat(css.paddingLeft) + parseFloat(css.paddingRight)) * scale(block);
    const room = Math.max(block.getBoundingClientRect().width, columnWidth(block)) - padding;
    const shrink = (text.match(PUNCT) || []).length * em / 2 + spaces * em / 9 + em / 20;
    if (natural > SHORT_EM * em && natural - shrink > room) return;
    const table = block.closest('table');
    block.classList.add('tech-keep');
    if (table.getBoundingClientRect().width > table.parentElement.getBoundingClientRect().width + 1)
      block.classList.remove('tech-keep');
  };

  // Keeps the end of a block together when its last line is too short; true when it changed the block.
  const keepLastLine = (block, list) => {
    if (settled.has(block)) return false;
    const { start, lines } = lastLine(list);
    if (lines < 2) return false;
    const em = emOf(block);
    const width = (from) => list[list.length - 1].rect.right - list[from].rect.left;
    if (width(start) >= MIN_EM * em) return false;
    settled.add(block);
    // keep units from the line before until the last line is long enough, never splitting a word
    let from = start;
    let pulled = 0;
    while (from > 0 && width(start) + pulled < MIN_EM * em) {
      from--;
      pulled += list[from].rect.width;
    }
    // a number stays with the measure word after it ("2 个"), a word stays whole (units are characters with no
    // space between them, in one text node)
    if (from > 0 && /\p{Script=Han}/u.test(list[from].ch || '') && /[0-9]/.test(list[from - 1].ch || '')) from--;
    while (from > 0 && !list[from].atom && WORD.test(list[from].ch) && !list[from - 1].atom
           && WORD.test(list[from - 1].ch) && list[from - 1].node === list[from].node
           && list[from - 1].offset + list[from - 1].size === list[from].offset) from--;
    const first = list[from], end = list[list.length - 1];
    const range = document.createRange();
    if (first.atom) range.setStartBefore(first.node);
    else range.setStart(first.node, first.offset);
    if (end.atom) range.setEndAfter(end.node);
    else range.setEnd(end.node, end.offset + end.size);
    const keep = document.createElement('span');
    keep.className = 'tech-keep';
    keep.append(range.extractContents());
    range.insertNode(keep);
    // a kept run too long for the line (a long formula) would stick out: leave that block alone
    const right = block.getBoundingClientRect().right - parseFloat(getComputedStyle(block).paddingRight) * scale(block);
    if (keep.getBoundingClientRect().right > right + 1) keep.replaceWith(...keep.childNodes);
    return true;
  };

  const lineBreaks = () => {
    for (const slide of document.querySelectorAll('.reveal .slides section.hypo-slide')) {
      if (done.has(slide) || getComputedStyle(slide).display === 'none') continue;
      done.add(slide);
      for (const content of slide.querySelectorAll('.hypo-slide-content')) {
        for (const [block, list] of units(content)) if (list.length) keepShortCell(block, list);
        // keeping text together in one table cell can reflow the others: repeat until nothing changes
        for (let pass = 0; pass < 4; pass++) {
          let changed = false;
          for (const [block, list] of units(content)) if (list.length && keepLastLine(block, list)) changed = true;
          if (!changed) break;
        }
      }
    }
  };

  const ready = document.fonts ? document.fonts.ready : Promise.resolve();
  ready.then(() => {
    if (deck.isReady()) lineBreaks();
    deck.on('ready', lineBreaks);
    deck.on('slidechanged', lineBreaks);
    deck.on('overviewshown', lineBreaks);
  });
})();
