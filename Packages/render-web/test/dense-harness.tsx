import {createRoot} from 'react-dom/client';
import {parseHypoDoc} from '@hypodoc/parser-core';
import {createRenderDocument,createSlideDeck} from '@hypodoc/render-model';
import {HypoDocSlideDeckRenderer} from '../src/HypoDocRenderer';
import '../src/styles.css';
const root=createRoot(document.getElementById('root')!);
(window as any).showDense=(source:string)=>root.render(<HypoDocSlideDeckRenderer deck={createSlideDeck(createRenderDocument(parseHypoDoc(source)))} mode="waterfall" resolveResource={p=>(window as any).denseResources?.[p]??null} />);
