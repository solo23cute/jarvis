const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'app/src/main/assets/index.html'), 'utf8');

/* Load the page's pure brain core (no DOM) with the two page helpers it
   uses stubbed the same way the page defines them. */
const block = html.match(/\/\* === TWO BRAINS: pure brain core[\s\S]*?\/\* === END pure brain core === \*\//);
assert.ok(block, 'pure brain core block present in index.html');
const JOKES = ['Jarvis joke one.'];
const pick = a => a[0];
const core = new Function('JOKES', 'pick',
  block[0] + ';return {brainOrDefault,brainAfterSwitch,brainSystemPrompt,' +
  'lilbearReply,lilbearBlueprint,jarvisReply,LILBEAR_JOKES,LILBEAR_PERSONA,JARVIS_PERSONA};')(JOKES, pick);

test('whole page script still parses', () => {
  const m = html.match(/<script>([\s\S]*)<\/script>/);
  assert.ok(m, 'script block found');
  new vm.Script(m[1]); // throws on a syntax error
});

test('brain switch: jarvis is the default, toggle flips both ways', () => {
  assert.equal(core.brainOrDefault(undefined), 'jarvis');
  assert.equal(core.brainOrDefault('jarvis'), 'jarvis');
  assert.equal(core.brainOrDefault('lilbear'), 'lilbear');
  assert.equal(core.brainOrDefault('anything else'), 'jarvis');
  assert.equal(core.brainAfterSwitch('jarvis'), 'lilbear');
  assert.equal(core.brainAfterSwitch('lilbear'), 'jarvis');
});

test('lilbear brain answers offline: greeting, identity, creator, thanks', () => {
  assert.match(core.lilbearReply('hi'), /Lilbear here — brain number two/);
  assert.match(core.lilbearReply('Hey lilbear!'), /brain number two/);
  assert.equal(core.lilbearReply('who made you'),
    'thatladybears made me. She is ThatLadyBears on Twitch.');
  assert.match(core.lilbearReply('who are you'), /second brain inside Jarvis Mobile/);
  assert.match(core.lilbearReply('thank you'), /Anytime, love/);
  assert.match(core.lilbearReply('how are you'), /doing great/);
  assert.match(core.lilbearReply('what can you do'), /blueprint/);
  assert.equal(core.lilbearReply('tell me a joke'), core.LILBEAR_JOKES[0]);
});

test('lilbear blueprint skill: screens, features, payments warning', () => {
  const out = core.lilbearReply(
    'take apart an app where people log in, chat with friends, watch videos and pay for a subscription');
  assert.match(out, /take that apart, bear-style/);
  assert.match(out, /sign-in screen/);
  assert.match(out, /Chat — people send messages/);
  assert.match(out, /Videos — people watch/);
  assert.match(out, /payments are never generated/);
  assert.match(out, /Rebuild plan, one step at a time/);
});

test('lilbear brain leaves Jarvis commands to Jarvis (fall-through)', () => {
  assert.equal(core.lilbearReply('open youtube'), null);
  assert.equal(core.lilbearReply('play my game'), null); // 1 feature only: no blueprint
  assert.equal(core.lilbearReply('turn on the flashlight'), null);
});

test('lilbear payments guard: direct money requests stop and ask Solo', () => {
  assert.match(core.lilbearReply('charge my card for the payment'),
    /I never generate payments, love/);
});

test('jarvis brain pure answers unchanged', () => {
  assert.match(core.jarvisReply('hello'), /I am Jarvis, red and black like your bears/);
  assert.equal(core.jarvisReply('tell me a joke'), 'Jarvis joke one.');
  assert.match(core.jarvisReply('what can you do'), /Bear Den Store/);
  assert.equal(core.jarvisReply('open youtube'), null); // a command, not a question
});

test('BYO model persona prompt switches with the brain', () => {
  const lil = core.brainSystemPrompt('lilbear');
  const jar = core.brainSystemPrompt('jarvis');
  assert.notEqual(lil, jar);
  assert.match(lil, /thatladybears made me/);
  assert.match(lil, /Lilbear, the second brain/);
  assert.match(jar, /original brain of Jarvis Mobile/);
  assert.ok(!/second brain/.test(jar));
  assert.match(lil + jar, /Payments are never generated/);
});
