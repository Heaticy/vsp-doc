import { createContext } from "react";

export const SheetNotes = createContext<ReadonlyMap<string, number>>(new Map());
export const SheetTypography = createContext(false);
