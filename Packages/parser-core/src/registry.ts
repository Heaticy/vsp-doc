export const SPEC_VERSION = "0.2.0-rc.1" as const;
export const REGISTRY_DIGEST =
  "sha256:f6d69e4861fae5e7cdc60d6be39ad8fff03a0432a48cb62d01f87a7bd72e42e8";

export interface DirectiveDefinition {
  attributes: Readonly<Record<string, { required?: boolean; values?: readonly string[]; list?: boolean }>>;
  requiresId?: boolean;
  empty?: boolean;
  parents?: readonly string[];
}

const title = { title: {} } as const;

export const DIRECTIVES: Readonly<Record<string, DirectiveDefinition>> = {
  dense: { attributes: { layout: { values: ["auto", "rows", "columns", "mosaic"] }, gap: {}, fontsize: {}, seed: {}, columns: {}, "column-weights": {}, "topic-order": { values: ["auto","source"] } } },
  topic: { attributes: { title: { required: true }, layout: { values: ["auto", "rows", "columns", "mosaic"] }, after: {} }, parents: ["dense"] },
  panel: { attributes: { title: {}, flow: { values: ["auto", "stack", "beside"] }, weight: {} }, parents: ["dense", "topic"] },
  note: { attributes: title },
  tip: { attributes: title },
  warning: { attributes: title },
  summary: { attributes: title },
  objective: { attributes: title },
  info: { attributes: title },
  task: { attributes: title },
  requirement: { attributes: title },
  deliverable: { attributes: title },
  checklist: { attributes: title },
  rubric: { attributes: title },
  question: {
    attributes: {
      title: {},
      label: {},
      numbered: { values: ["true", "false"] },
    },
  },
  hint: { attributes: title, parents: ["qa"] },
  answer: { attributes: { title: {}, choices: { list: true } }, parents: ["qa"] },
  solution: { attributes: title, parents: ["qa"] },
  qa: {
    attributes: {
      title: {},
      kind: { required: true, values: ["open", "single-choice", "multiple-choice"] },
    },
    requiresId: true,
  },
  figure: {
    attributes: { src: { required: true }, caption: {}, label: {} },
    empty: true,
  },
  ref: { attributes: { target: { required: true } }, empty: true },
  choices: { attributes: {}, parents: ["qa"] },
  choice: { attributes: {}, requiresId: true, parents: ["choices"] },
  table: {
    attributes: {
      kind: { values: ["default", "comparison", "checklist", "rubric"] },
      caption: {},
    },
    requiresId: true,
  },
};

export const PROFILES = ["core", "book", "article", "beamer"] as const;
