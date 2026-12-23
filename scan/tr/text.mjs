// Turns the English page and scoring engine into the Turkish ones. page.txt and engine.txt hold the swaps:
//   - exact English source, all on one line. " ⋯ " stands for everything in between.
//   + what replaces it, on one or more lines
// Every swap must still be found, so changing an English text without its Turkish twin stops the build instead of showing English in the Turkish app.
import { readFileSync } from 'node:fs';
function swap(source, file, fill = {}) {
  const list = [];
  for (const line of readFileSync(new URL(file, import.meta.url), 'utf8').split('\n')) {
    if (line.startsWith('- ')) list.push([line.slice(2), []]); else if (line.startsWith('+ ')) list.at(-1)[1].push(line.slice(2));
  }
  const lost = [];
  for (const [from, to] of list) {
    const text = to.join('\n').replace(/%([A-Z]+)%/g, (all, k) => fill[k] ?? all), [start, end] = from.split(' ⋯ ');
    if (end === undefined) { if (source.includes(from)) source = source.split(from).join(text); else lost.push(from); continue; }
    const a = source.indexOf(start), b = a < 0 ? -1 : source.indexOf(end, a + start.length);
    if (b < 0) lost.push(from); else source = source.slice(0, a) + text + source.slice(b + end.length);
  }
  if (lost.length) throw new Error(`${file}: these English texts are gone from the page, update their Turkish twins:\n${lost.join('\n')}`);
  return source;
}
export const turkish = (page, shown) => swap(page, 'page.txt', { ALSO: JSON.stringify(Object.fromEntries(Object.entries(shown).filter(([, v]) => v[1]).map(([t, v]) => [t, v[1]]))) });
export const turkishEngine = engine => swap(engine, 'engine.txt');
