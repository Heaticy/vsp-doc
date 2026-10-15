# Ink-paper handout artwork

`ink-paper.png` is AI-generated stationery created for HypoDoc with the built-in image generation tool (2026-09-29). It is opaque RGB artwork, not a scanned historical painting. It contains no course material or text. The full image is used without an opacity overlay, landscape crop, or white mask. Body text must finish above the illustrated bottom region.

The matching Web asset is `Packages/render-web/src/assets/ink-paper.png`; tests check that both backends ship identical bytes.

`directives.json` is a generated projection of `Spec/registry/features.json`, limited to registered block names, canonical attributes, required IDs and empty-content constraints. It is a renderer capability guard, not a replacement semantic specification. The drift test verifies its projection against the Spec checkout; existing document filters retain assessment/reference validation.
