// Regenerate the static Worker module from the editable UTF-8 survey data.
import {readFile, writeFile} from 'node:fs/promises';
const rows = JSON.parse(await readFile(new URL('../data/knowledge.json', import.meta.url), 'utf8'));
if (!Array.isArray(rows) || rows.length < 15) throw new Error('Expected at least 15 entries');
for (const item of rows) {
  if (![item.question, item.topic, item.answer].every(s => typeof s === 'string' && s.trim())
      || !Array.isArray(item.keywords) || !item.keywords.every(k => typeof k === 'string' && k.trim())) {
    throw new Error('Invalid entry ' + item.id);
  }
}
const moduleText = 'export default ' + JSON.stringify(rows, null, 2) + ';\n';
const target = new URL('../cloud/src/knowledge.mjs', import.meta.url);
const current = await readFile(target, 'utf8').catch(error => {
  if (error.code !== 'ENOENT') throw error;
  return '';
});
if (current.replaceAll('\r\n', '\n') !== moduleText) {
  await writeFile(target, moduleText, 'utf8');
  console.log('Updated cloud/src/knowledge.mjs');
} else {
  console.log('Already in sync');
}
