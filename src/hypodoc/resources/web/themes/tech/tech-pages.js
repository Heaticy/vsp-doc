// Section, subsection and closing pages of the tech theme put their text where the PDF does. There TikZ
// anchors the bottom of the text box 6 mm below the middle of the page, and that bottom is the depth of
// the box's last line: the lowest glyph on it, so a "g" or "y" lifts the text above where a line of
// Chinese leaves it. CSS sets a line by font metrics instead, so this script measures the glyphs of the
// last line and sets the text block's bottom to match (tech.css: --tech-anchor, in canvas pixels).
(() => {
  const deck = window.Reveal;
  if (!deck) return;
  const pen = document.createElement('canvas').getContext('2d');
  const fontOf = element => {
    const css = getComputedStyle(element);
    return `${css.fontWeight} ${css.fontSize} ${css.fontFamily}`;
  };
  // Characters of the element's last line, each with the element that sets its font.
  const lastLine = element => {
    const chars = [];
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      for (let i = 0; i < node.data.length; i++) {
        if (!node.data[i].trim()) continue;
        range.setStart(node, i);
        range.setEnd(node, i + 1);
        const rect = range.getBoundingClientRect();
        if (rect.height) chars.push({ char: node.data[i], owner: node.parentElement, top: rect.top });
      }
    }
    const top = Math.max(...chars.map(c => c.top));
    return chars.filter(c => c.top > top - 1);
  };
  const place = section => {
    const text = section.querySelector(':scope > .hypo-divider-text');
    const last = text?.lastElementChild;
    if (!last || !section.getClientRects().length) return;
    const line = lastLine(last);
    if (!line.length) return;
    let depth = 0;
    for (const { char, owner } of line) {
      pen.font = fontOf(owner);
      depth = Math.max(depth, pen.measureText(char).actualBoundingBoxDescent);
    }
    // Distance from the bottom of the last line box up to its baseline: half-leading plus the descent of
    // the first face of the stack, which sets the line's baseline.
    pen.font = fontOf(last);
    const metrics = pen.measureText('x');
    const lineHeight = parseFloat(getComputedStyle(last).lineHeight);
    const baseline = (lineHeight - metrics.fontBoundingBoxAscent - metrics.fontBoundingBoxDescent) / 2
      + metrics.fontBoundingBoxDescent;
    const anchor = parseFloat(getComputedStyle(text).getPropertyValue('--tech-anchor'));
    text.style.bottom = `${anchor + depth - baseline}px`;
    section.dataset.techPlaced = '';
  };
  const placeAll = () => {
    document.querySelectorAll('.reveal .slides > section.hypo-divider:not([data-tech-placed])').forEach(place);
  };
  // HypoDeck fits a slide's content on slide changes, resizes and font loads. A picture that loads later, or that
  // the light palette swaps in (CSS content: url(...)), changes the content's height after that: fit again
  // whenever a slide's content changes size (HypoDeck's own scale is a transform, which does not), and when the
  // palette changes. Started with the deck ready, as the slide elements may be rebuilt until then.
  const refit = () => window.HypoDeck?.fit?.();
  const start = () => {
    placeAll();
    deck.on('slidechanged', placeAll);
    if (window.ResizeObserver) {
      const watch = new ResizeObserver(refit);
      document.querySelectorAll('.reveal .slides .hypo-slide-content').forEach(content => watch.observe(content));
    }
    new MutationObserver(() => requestAnimationFrame(refit))
      .observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  };
  const ready = document.fonts ? document.fonts.ready : Promise.resolve();
  ready.then(() => (deck.isReady() ? start() : deck.on('ready', start)));
})();
