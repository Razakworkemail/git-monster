// The shared tables (trait pools, shape profiles, game numbers). They live in ../data.json, which is
// exported from the Python package by tools/export_data.py, so the CLI and this page can never disagree.
export const D = {};

/** Fill D from the parsed JSON (the page fetches it; the node tests read the file). */
export function setData(obj) {
  for (const k of Object.keys(D)) delete D[k];
  Object.assign(D, obj);
}
