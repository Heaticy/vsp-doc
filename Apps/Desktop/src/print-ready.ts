/** Wait for asynchronously rendered diagrams; never silently print a spinner. */
export async function waitForPrintReady(root: HTMLElement, signal: AbortSignal): Promise<void> {
  const deadline = Date.now() + 15_000;
  while (root.querySelector(".hd-diagram-loading,.hd-dense:not([data-dense-status=ready]):not([data-dense-status=error])")) {
    signal.throwIfAborted();
    if (Date.now() > deadline) throw new Error("Diagrams or slide layouts are still rendering. Try printing again after the preview is ready.");
    await new Promise(resolve => window.setTimeout(resolve, 50));
  }
  signal.throwIfAborted();
  const layoutError=root.querySelector(".hd-dense-error");
  if(layoutError) throw new Error(`Slide layout could not fit the content: ${layoutError.textContent}`);
  if (root.querySelector(".hd-inline-error, .hd-block-fallback, .hd-resource-blocked, .hd-figure-placeholder,.hd-dense-error")) {
    throw new Error("A diagram or image could not be rendered. Fix it before printing.");
  }
  const images = Array.from(root.querySelectorAll<HTMLImageElement>("img"));
  images.forEach(image => { image.loading = "eager"; });
  let timeout: ReturnType<typeof setTimeout> | undefined;
  try {
    await Promise.race([
      Promise.all([document.fonts.ready, ...images.map(image => image.decode().catch(() => {
        throw new Error("A diagram or image could not be rendered. Fix it before printing.");
      }))]),
      new Promise((_, reject) => { timeout = setTimeout(() => reject(new Error("Print resources timed out. Check images and try again.")), 15_000); }),
    ]);
  } finally { clearTimeout(timeout); }
  signal.throwIfAborted();
}
