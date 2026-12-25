// A small document for the page's own scripts: it reads the HTML that board_page.py writes, knows the selectors that board_page.js
// uses, and nothing else. An unknown selector is an error, never an empty answer. No packages.
const fs = require('fs'), vm = require('vm');
const {page, steps, world} = JSON.parse(fs.readFileSync(0, 'utf8'));
const VOID = new Set(['input', 'br', 'meta', 'img', 'link', 'hr']);
const plain = t => t.replace(/&(lt|gt|quot|amp|#x27|#39);/g, (_, n) => ({lt: '<', gt: '>', quot: '"', amp: '&'}[n] || "'"));

class El {
  constructor(tag, attrs, up) { this.tag = tag; this.attrs = attrs; this.parentElement = up; this.nodes = []; this.listeners = {}; this.scrolled = 0;
    this.checked = 'checked' in attrs; this.typed = attrs.value || ''; }
  get tagName() { return this.tag.toUpperCase(); }
  get id() { return this.attrs.id || ''; }
  get children() { return this.nodes.filter(n => n instanceof El); }
  get textContent() { return this.nodes.map(n => n instanceof El ? n.textContent : n).join(''); }
  set textContent(t) { this.nodes = [String(t)]; }
  get value() { return this.typed; } set value(v) { this.typed = String(v); }
  get hidden() { return 'hidden' in this.attrs; } set hidden(v) { if (v) this.attrs.hidden = ''; else delete this.attrs.hidden; }
  get open() { return 'open' in this.attrs; } set open(v) { if (v) this.attrs.open = ''; else delete this.attrs.open; }
  get classList() { return {contains: n => (this.attrs.class || '').split(/\s+/).includes(n),
    add: n => { this.attrs.class = ((this.attrs.class || '') + ' ' + n).trim(); }}; }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  removeAttribute(k) { delete this.attrs[k]; }
  hasAttribute(k) { return k in this.attrs; }
  addEventListener(kind, f) { (this.listeners[kind] ||= []).push(f); }
  fire(kind) { const e = {preventDefault() { e.stopped = true; }}; (this.listeners[kind] || []).forEach(f => f(e)); return e; }
  click() { return this.fire('click'); }
  scrollIntoView() { this.scrolled += 1; }
  focus() { document.activeElement = this; }
  contains(e) { for (let at = e; at; at = at.parentElement) if (at === this) return true; return false; }
  getBoundingClientRect() { return {top: 0, bottom: 300}; }
  closest(sel) { for (let e = this; e; e = e.parentElement) if (fits(e, sel)) return e; return null; }
  * walk() { for (const c of this.children) { yield c; yield* c.walk(); } }
  querySelectorAll(sel) { return [...this.walk()].filter(e => fits(e, sel, this)); }
  querySelector(sel) { for (const e of this.walk()) if (fits(e, sel, this)) return e; return null; }
}
const parsed = new Map();
function parse(sel) {
  if (!parsed.has(sel)) parsed.set(sel, sel.split(',').map(one => one.trim().replace(/\s*>\s*/g, ' > ').split(/\s+/)));
  return parsed.get(sel);
}
function simple(e, part) {
  let rest = part;
  const eat = re => { const m = re.exec(rest); if (m) rest = rest.slice(m[0].length); return m; };
  let m = eat(/^[a-z][a-z0-9]*/); if (m && e.tag !== m[0]) return false;
  while (rest) {
    if ((m = eat(/^#([\w-]+)/))) { if (e.id !== m[1]) return false; }
    else if ((m = eat(/^\.([\w-]+)/))) { if (!e.classList.contains(m[1])) return false; }
    else if ((m = eat(/^\[([\w-]+)(?:="([^"]*)")?\]/))) { if (!e.hasAttribute(m[1]) || (m[2] !== undefined && e.getAttribute(m[1]) !== m[2])) return false; }
    else if ((m = eat(/^:not\(\[([\w-]+)\]\)/))) { if (e.hasAttribute(m[1])) return false; }
    else throw new Error('selector not known to the test document: ' + part);
  }
  return true;
}
function fits(e, sel) {
  return parse(sel).some(parts => {
    const climb = (at, i) => {
      if (!simple(at, parts[i])) return false;
      if (i === 0) return true;
      if (parts[i - 1] === '>') return !!at.parentElement && climb(at.parentElement, i - 2);
      for (let up = at.parentElement; up; up = up.parentElement) if (climb(up, i - 1)) return true;
      return false;
    };
    return climb(e, parts.length - 1);
  });
}
const root = new El('#document', {}, null), scripts = [];
let at = root;
const token = /<!--[\s\S]*?-->|<!doctype[^>]*>|<(script|style)\b[^>]*>([\s\S]*?)<\/\1>|<\/([a-z0-9]+)>|<([a-z][a-z0-9]*)((?:\s+[\w:-]+(?:=(?:"[^"]*"|[^\s">]+))?)*)\s*\/?>|[^<]+/gi;
let end = 0;
for (const m of page.matchAll(token)) {
  if (m.index !== end) throw new Error('markup not understood near: ' + page.slice(end, end + 80));
  end = m.index + m[0].length;
  if (m[1]) { if (m[1] === 'script') scripts.push(m[2]); }
  else if (m[3]) { while (at !== root && at.tag !== m[3]) throw new Error(`</${m[3]}> closes <${at.tag}> near: ` + page.slice(m.index - 60, end)); at = at.parentElement; }
  else if (m[4]) {
    const attrs = {};
    for (const a of m[5].matchAll(/([\w:-]+)(?:=(?:"([^"]*)"|([^\s">]+)))?/g)) attrs[a[1]] = plain(a[2] ?? a[3] ?? '');
    const e = new El(m[4], attrs, at); at.nodes.push(e); if (!VOID.has(m[4])) at = e;
  } else if (!m[0].startsWith('<!')) at.nodes.push(plain(m[0]));
}
if (at !== root || end !== page.length) throw new Error('markup left open: ' + at.tag);

const document = {documentElement: root.children[0], getElementById: id => { for (const e of root.walk()) if (e.id === id) return e; return null; },
  querySelector: s => root.querySelector(s), querySelectorAll: s => root.querySelectorAll(s)};
const saved = world.stored ? {'nmai-theme': world.stored} : {}, asked = [], timers = [], later = [], listeners = {}, moves = [];
const location = {hash: world.hash || '', protocol: 'https:'};
const Clock = world.now ? class extends Date { static now() { return Date.parse(world.now); } } : Date;
const scope = {later, document, location, saved, asked, timers, moves, listeners, console, JSON, Math, Object, Date: Clock, decodeURIComponent, scrollY: 0,
  history: {pushState: (_, __, to) => { location.hash = to; }}, scrollTo: (x, y) => moves.push(y),
  localStorage: {getItem: k => { if (world.noStorage) throw new Error('denied'); return saved[k] ?? null; },
    setItem: (k, v) => { if (world.noStorage) throw new Error('denied'); saved[k] = v; }},
  matchMedia: () => ({matches: !!world.dark}), addEventListener: (k, f) => { (listeners[k] ||= []).push(f); },
  fetch: async url => { asked.push(url); const next = world.market ? world.market.shift() : null; return {ok: !!next, json: async () => next}; },
  setInterval: (f, ms) => { timers.push({f, ms}); },
  setTimeout: (f, ms) => { later.push({f, ms}); return later.length; }, clearTimeout: n => { if (n) later[n - 1] = null; }};
scope.window = scope;
vm.createContext(scope);
for (const s of scripts) vm.runInContext(s, scope);
(async () => {
  await new Promise(r => setImmediate(r));
  const tools = `const one = s => document.querySelector(s), all = s => document.querySelectorAll(s), id = i => document.getElementById(i);
const root = document.documentElement, shown = s => all(s).filter(e => !e.hidden), letters = t => { id('q').value = t; id('q').fire('input'); };
const waited = () => { const due = later.filter(Boolean); later.length = 0; due.forEach(x => x.f()); return due.map(x => x.ms); }, type = t => { letters(t); waited(); };
const go = h => { location.hash = h; listeners.hashchange.forEach(f => f()); }, rest = () => new Promise(r => tick(r));`;
  scope.tick = setImmediate;
  const out = await vm.runInContext(`(async () => { ${tools}\n${steps}\n})()`, scope);
  process.stdout.write(JSON.stringify(out ?? null));
})().catch(e => { console.error(e); process.exitCode = 1; });
