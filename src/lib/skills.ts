const aliases: Record<string, string> = {
  js: "javascript", ts: "typescript", "react.js": "react", reactjs: "react",
  "node.js": "nodejs", node: "nodejs", "vue.js": "vue", vuejs: "vue",
};
export function normalizeSkill(value: string) {
  const key = value.trim().toLowerCase().replace(/\s+/g, " ");
  return aliases[key] || key;
}
export function parseSkills(value: string) {
  return [...new Set(value.split(/[,;\n]/).map(normalizeSkill).filter(Boolean))];
}
export function skillMatch(required: string[], owned: string[]) {
  const unique = [...new Map(required.filter(s => s.trim()).map(s => [normalizeSkill(s), s])).values()];
  const matched = unique.filter(skill => owned.includes(normalizeSkill(skill)));
  const missing = unique.filter(skill => !owned.includes(normalizeSkill(skill)));
  return { matched, missing, total: unique.length,
    percent: unique.length ? Math.round(matched.length / unique.length * 100) : null };
}
