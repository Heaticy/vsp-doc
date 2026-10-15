import { useEffect, useRef, type ReactNode } from 'react';
import { denseCss, layoutDenseSlides } from '@hypodoc/render-model';
import type { DirectiveNode } from '@hypodoc/parser-core';

export function DenseLayout({node,children}:{node:DirectiveNode;children:ReactNode}) {
  const ref=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    const el=ref.current;if(!el)return;let cancelled=false;let scheduled=0;
    const update=()=>{cancelAnimationFrame(scheduled);scheduled=requestAnimationFrame(()=>{if(!cancelled&&el.parentElement)void layoutDenseSlides(el.parentElement);});};
    update();const resize=new ResizeObserver(update);resize.observe(el.parentElement!);
    el.addEventListener('load',update,true);
    return()=>{cancelled=true;cancelAnimationFrame(scheduled);resize.disconnect();el.removeEventListener('load',update,true);};
  },[node]);
  return <><style>{denseCss}</style><div ref={ref} className="hd-dense" data-layout={String(node.attributes.layout??'auto')} data-gap={String(node.attributes.gap??1.5)} data-fontsize={String(node.attributes.fontsize??7)} data-seed={String(node.attributes.seed??0)} data-columns={String(node.attributes.columns??0)} data-column-weights={String(node.attributes['column-weights']??'')} data-topic-order={String(node.attributes['topic-order']??'auto')}>{children}</div></>;
}
