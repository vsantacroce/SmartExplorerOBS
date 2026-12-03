// Génère src/generated/charte.json et prompts.json à partir de ../skill (source unique).
import fs from 'node:fs'; import path from 'node:path'; import YAML from 'yaml';
const root = path.resolve(import.meta.dirname, '..', '..', 'skill');
const out = path.resolve(import.meta.dirname, '..', 'src', 'generated'); fs.mkdirSync(out, { recursive: true });
const charte = YAML.parse(fs.readFileSync(path.join(root, 'charte.yaml'), 'utf8'));
fs.writeFileSync(path.join(out, 'charte.json'), JSON.stringify(charte, null, 1));
const prompts = {};
for (const f of fs.readdirSync(path.join(root, 'agents'))) {
  const md = fs.readFileSync(path.join(root, 'agents', f), 'utf8');
  const sec = (title) => { const m = md.match(new RegExp('## ' + title + '[^\\n]*\\n([\\s\\S]*?)(?=\\n## |$)')); return m ? m[1].trim() : ''; };
  const relance = (sec('Relance').match(/`([^`]+)`/) || [])[1] || 'Ta réponse précédente a été refusée : {motif}. Recommence en respectant strictement les règles.';
  prompts[f.replace(/\.md$/, '')] = { system: sec('Consigne'), relance };
  if (!prompts[f.replace(/\.md$/, '')].system) throw new Error('Consigne vide : ' + f);
}
fs.writeFileSync(path.join(out, 'prompts.json'), JSON.stringify(prompts, null, 1));
console.log('charte + prompts générés :', Object.keys(prompts).join(', '));
