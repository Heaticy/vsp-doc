import { useEffect, useRef, type ReactNode } from "react";

/** Keep keyboard focus inside a modal, and return it to its trigger on close. */
export function Dialog({ titleId, onCancel, children }: {
  titleId: string;
  onCancel(): void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLElement>(null);
  const cancel = useRef(onCancel);
  cancel.current = onCancel;
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    const dialog = ref.current!;
    const controls = () => Array.from(dialog.querySelectorAll<HTMLElement>(
      'button:not(:disabled), input:not(:disabled), [tabindex="0"]',
    ));
    (controls()[0] ?? dialog).focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        cancel.current();
      } else if (event.key === "Tab") {
        const items = controls();
        const index = items.indexOf(document.activeElement as HTMLElement);
        if (!items.length) { event.preventDefault(); dialog.focus(); }
        else if (event.shiftKey && index <= 0) { event.preventDefault(); items.at(-1)!.focus(); }
        else if (!event.shiftKey && (index < 0 || index === items.length - 1)) { event.preventDefault(); items[0]!.focus(); }
      }
    };
    dialog.addEventListener("keydown", onKey);
    return () => { dialog.removeEventListener("keydown", onKey); if (previous?.isConnected) previous.focus(); };
  }, []);
  return <div className="dialog-backdrop" onPointerDown={event => {
    if (event.target === event.currentTarget) onCancel();
  }}>
    <section ref={ref} tabIndex={-1} className="settings-dialog" role="dialog" aria-modal="true" aria-labelledby={titleId}>
      {children}
    </section>
  </div>;
}
