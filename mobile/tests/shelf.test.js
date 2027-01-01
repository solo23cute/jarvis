const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'app/src/main/assets/index.html'), 'utf8');

/* Load the page's pure brain core (no DOM) the same way brain.test.js
   does, returning the brain-shelf functions alongside the core. */
const block = html.match(/\/\* === TWO BRAINS: pure brain core[\s\S]*?\/\* === END pure brain core === \*\//);
assert.ok(block, 'pure brain core block present in index.html');
const JOKES = ['Jarvis joke one.'];
const pick = a => a[0];
const core = new Function('JOKES', 'pick',
  block[0] + ';return {BRAIN_SHELF,shelfEntry,shelfFits,shelfState,shelfPick,'
  + 'shelfSetPick,shelfMarkDownloaded,shelfStatusText};')(JOKES, pick);

test('shelf catalog: five brains, plain labels, A17 sizes', () => {
  assert.equal(core.BRAIN_SHELF.length, 5);
  const ids = core.BRAIN_SHELF.map(e => e.id);
  assert.deepEqual(ids, ['swift-cub', 'quick-bear', 'steady-bear', 'clever-bear', 'big-bear']);
  for (const e of core.BRAIN_SHELF) {
    assert.ok(e.label && e.blurb, e.id + ' carries plain words');
    assert.ok(e.size > 0 && e.url.startsWith('https://huggingface.co/'), e.id + ' has a free home');
  }
});

test('fit check is conservative: the big brain is honestly tight', () => {
  assert.equal(core.shelfFits(core.shelfEntry('clever-bear')), 'fits');
  assert.equal(core.shelfFits(core.shelfEntry('big-bear')), 'tight');
  assert.equal(core.shelfEntry('nope'), null);
});

test('picks are per brain and persist in the store shape', () => {
  const store = {};
  assert.equal(core.shelfPick(store, 'jarvis'), null);
  const e = core.shelfSetPick(store, 'jarvis', 'steady-bear');
  assert.equal(e.name, 'Qwen2.5 1.5B');
  core.shelfSetPick(store, 'lilbear', 'swift-cub');
  assert.equal(core.shelfPick(store, 'jarvis').id, 'steady-bear');
  assert.equal(core.shelfPick(store, 'lilbear').id, 'swift-cub');
  assert.equal(core.shelfSetPick(store, 'jarvis', 'nope'), null);
  assert.equal(core.shelfPick(store, 'jarvis').id, 'steady-bear');
});

test('downloaded marks land per brain file, never invented', () => {
  const store = {};
  assert.equal(core.shelfMarkDownloaded(store, 'quick-bear'), true);
  assert.equal(core.shelfState(store).downloaded['quick-bear'], true);
  assert.equal(core.shelfMarkDownloaded(store, 'nope'), false);
});

test('status text is honest about the missing runtime', () => {
  const store = {};
  core.shelfSetPick(store, 'jarvis', 'clever-bear');
  const text = core.shelfStatusText(store, 'jarvis');
  assert.ok(text.includes('Qwen2.5 3B'));
  assert.ok(text.includes('cannot run a downloaded brain yet'),
    'the shelf never claims a pick is thinking');
  assert.ok(core.shelfStatusText(store, 'lilbear').includes('no shelf brain yet'));
});

test('shelf UI is wired into the page', () => {
  assert.ok(html.includes('id="shelfList"'), 'shelf list container present');
  assert.ok(html.includes('renderShelf()'), 'shelf renders on load');
  assert.ok(html.includes('BRAIN SHELF'), 'shelf section is labelled');
});
