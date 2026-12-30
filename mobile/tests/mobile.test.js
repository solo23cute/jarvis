const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const root = path.join(__dirname, '..');
const read = p => fs.readFileSync(path.join(root, p), 'utf8');
const html = read('app/src/main/assets/index.html');
const manifest = read('app/src/main/AndroidManifest.xml');
const gradle = read('app/build.gradle');
const service = read('app/src/main/java/com/thatladybear/jarvis/JarvisAutoplayService.java');
const main = read('app/src/main/java/com/thatladybear/jarvis/MainActivity.java');

test('Android 7-16 range', () => {
  assert.match(gradle, /minSdk 24/);
  assert.match(gradle, /targetSdk 35/);
  assert.match(manifest, /minSdkVersion="24"/);
});
test('Bear Red/Black HUD like desktop', () => {
  for (const s of ['J.A.R.V.I.S', '// SYSTEM', '// SUBSYSTEMS', '// SESSION', '// DIRECTIVES',
    '// QUICK COMMANDS', '// DIALOGUE TERMINAL', 'WAVEFORM 72-BAR', 'Bear'])
    assert.ok(html.includes(s), s);
});
test('voice, coding, levels, store, autoplay UI', () => {
  for (const s of ['Talk to Jarvis', 'CODING HELP', 'LEVEL DESIGNER', 'BEAR DEN STORE',
    'GAME AUTOPLAY', 'CREATE A GAME BY VOICE', 'Install game', 'Export game file'])
    assert.ok(html.includes(s), s);
});
test('all-genre level creation', () => {
  for (const g of ['Endless Runner', 'Platformer', 'Puzzle', 'Racing', 'RPG / Adventure',
    'Horror', 'Rhythm / Music', 'Boss Battle', 'Story / Visual Novel'])
    assert.ok(html.includes(g), g);
});
test('game templates incl humanized 3D city', () => {
  for (const s of ['runner', 'shooter', 'clicker', 'catch', 'quiz', 'maze', 'city3d', 'Bear Den Café'])
    assert.ok(html.includes(s), s);
});
test('created games auto-add to Bear Den Store', () => {
  assert.match(html, /addCreatedToStore/);
  assert.match(html, /storeCreated/);
});
test('autoplay: permission, stop, session cap, no online cheating', () => {
  assert.match(manifest, /JarvisAutoplayService/);
  assert.match(manifest, /BIND_ACCESSIBILITY_SERVICE/);
  assert.match(service, /STOP/);
  assert.match(service, /Math\.min\(minutes, 120\)/);
  assert.match(service, /multiplayer/);
  assert.match(service, /BLOCKED_WORDS/);
  assert.match(main, /openAccessibilitySettings/);
  assert.match(html, /value="120"/);
});
test('install with permission prompt', () => {
  assert.match(main, /requestPinShortcut/);
  assert.match(main, /canRequestPackageInstalls/);
  assert.match(html, /Install “/);
});
test('no secrets in mobile sources', () => {
  for (const src of [html, manifest, service, main])
    assert.ok(!/(api[_-]?key|password\s*=|BEGIN .*PRIVATE KEY)/i.test(src));
});

test('agent: games first, capsule, ask screen, goals, safety gates', () => {
  const agentStore = read('app/src/main/java/com/thatladybear/jarvis/AgentStore.java');
  const receiver = read('app/src/main/java/com/thatladybear/jarvis/AgentTaskReceiver.java');
  for (const s of ['JARVIS AGENT — GAMES FIRST, APPS TOO', 'floating capsule',
    'ASK ABOUT THIS SCREEN', 'GRIND · COLLECT · LEVEL', 'SKILLS LEARNED',
    'TASK HISTORY', 'SCHEDULED / CONDITIONAL', 'BRING YOUR OWN MODEL',
    'key is never saved', 'Banking and payment apps are blocked'])
    assert.ok(html.includes(s), s);
  for (const s of ['showCapsule', 'askAboutScreen', 'runAgentTask', 'BLOCKED_PACKAGES',
    'RISKY_WORDS', 'agentMaxSteps', 'Hold', 'STOP'])
    assert.ok(service.includes(s), s);
  assert.match(agentStore, /addSkill/);
  assert.match(agentStore, /addHistory/);
  assert.match(receiver, /conditionMet/);
  assert.match(manifest, /AgentTaskReceiver/);
  assert.match(main, /callLogSummary/);
  assert.match(main, /scheduleAgentTask/);
  assert.ok(!/localStorage\.setItem\([^)]*modelKey/.test(html), 'model key must not be saved');
});

test('tablet to computer + lilbear playful voice', () => {
  for (const s of ['TABLET TO COMPUTER', 'Connect to my computer', 'Pairing code',
    'Same WiFi only, no cloud', 'pcPair', 'pcDisconnect', 'SEND TO PC',
    'Lilbear Playful', 'lilbear:[1.15,1.05]', 'playfulReply',
    'Jarvis remembers this tablet', 'no code needed', 'pcForget',
    'Forget this computer', 'Disconnect (remember me)', '/api/tablet/forget',
    'pcStatus(true)', 'readScreenAloud', 'doWhatScreenSays', 'pointAtScreen', 'clickOnScreen', 'dictateType', 'playDrama', 'dramaControl', 'claimRewards', 'Read my screen aloud', 'Call Jarvis', 'startCall', 'endCall', 'interruptCall',
    'toggleCallMute', 'human3d', 'Real human characters', 'humanKitHtml'])
    assert.ok(html.includes(s), s);
  assert.match(main, /pcRequest/);
  assert.match(main, /readAsset/);
  assert.match(main, /isPrivateLanIp/);
  assert.match(gradle, /versionName '1.4.0'/);
});

test('github connect mobile: connect once, repos/files/branch/commit/PR/actions, ask merge/delete', () => {
  for (const s of ['GITHUB — YOUR REPOS', 'Connect GitHub', 'My repos', 'ghConnect',
    'ghLoadRepos', 'ghBrowse', 'ghNewBranch', 'ghCommit', 'ghOpenPr', 'ghActions',
    'ghMergePr', 'ghDeleteFile', 'ghDeviceStart', 'Device sign-in',
    'Jarvis remembers you', 'asks before merge or delete',
    'Merge cancelled. Nothing changed.', 'Delete cancelled. Nothing changed.'])
    assert.ok(html.includes(s), s);
  assert.match(main, /ghSaveToken/);
  assert.match(main, /AndroidKeyStore/);
  assert.match(main, /AES\/GCM\/NoPadding/);
  assert.match(main, /ghForget/);
  assert.ok(!/ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}/.test(html + main),
    'no hardcoded GitHub token');
});

test('three brains inside the app: Lilbear and Ultron profiles + in-app switch', () => {
  for (const s of ['brainBtn', 'brainSel', 'brainLine', 'brainStatus',
    'toggleBrain', 'setBrain', 'applyBrain', 'activeBrain', 'brainName',
    'whichBrainText', 'askLilbear', 'askUltron', 'askJarvis', 'askBoth', 'bothIntro',
    'lilbearReply', 'lilbearBlueprint', 'jarvisReply', 'ultronReply', 'ULTRON_PERSONA', 'ULTRON_HELP', 'LILBEAR_PERSONA',
    'JARVIS_PERSONA', 'brainSystemPrompt', 'thatladybears made me',
    'brain number two', 'Lil-Bear AI Studio'])
    assert.ok(html.includes(s), s);
  // the switch persists in the same on-device store as theme/voice style,
  // defaults to jarvis, and is written through the existing save()
  assert.match(html, /store\.brain=brainOrDefault\(store\.brain\)/);
  assert.match(html, /function setBrain\(name,announce\)\{store\.brain=brainOrDefault\(name\);save\(\);applyBrain\(\);/);
  // quick buttons from PR #24 now land on real in-app handling
  assert.match(html, /\^ask lilbear/);
  assert.match(html, /\^ask ultron/);
  assert.match(html, /\^\(\?:both\|all\) brains/);
  assert.match(html, /value="ultron"/);
  assert.match(html, /t==='switch brain'/);
  // the active brain is always labelled: header button + subsystem line
  assert.match(html, /id="brainBtn"[^>]*>🧠 Jarvis<\/button>/);
  assert.match(html, /BRAIN: <span id="brainLine">JARVIS<\/span>/);
});

test('BYO model answers as the active brain; key still session-only', () => {
  assert.match(html, /function askOwnModelAs\(brain,prompt,cb\)/);
  assert.match(html, /role:'system',content:brainSystemPrompt\(brain\)/);
  assert.match(html, /function askOwnModel\(prompt,cb\)\{askOwnModelAs\(activeBrain\(\),prompt,cb\);\}/);
  assert.match(html, /answers as whichever brain is active/);
});

test('jarvis brain behaviour unchanged by three brain profiles', () => {
  assert.ok(html.includes("return done('I heard you. I can do that best with a command like: open YouTube"),
    'original Jarvis fallback line still present');
  assert.match(html, /if\(activeBrain\(\)==='lilbear'\)return done\(LILBEAR_FALLBACK\);/);
  assert.match(html, /if\(activeBrain\(\)==='ultron'\)/);
  assert.match(html, /log\(brainName\(\),text\)/, 'speaker label follows the active brain');
});

test('game engine front door: describe, picture, checklist, get the game', () => {
  for (const s of ['GAME ENGINE — BUILD MY GAME', 'engineDesc', 'engineConcept',
    'engineBuild', 'engineStatus', 'engineGetApk', 'Get my game on this phone',
    'Build status / checklist', 'engineArt', 'engineTarget', 'engineSlug',
    'engineVoice', 'voiceTarget===\'engineDesc\''])
    assert.ok(html.includes(s), s);
  assert.match(main, /pcDownloadApk/);
  assert.match(main, /api\/tablet\/apk/);
  assert.match(main, /apkprovider/);
  assert.match(manifest, /REQUEST_INSTALL_PACKAGES/);
  assert.match(manifest, /ApkProvider/);
  const provider = read('app/src/main/java/com/thatladybear/jarvis/ApkProvider.java');
  assert.match(provider, /JarvisGames/);
  assert.match(provider, /application\/vnd.android.package-archive/);
});


test('Paid OpenAI Live voice is removed; free Wingman phone control stays', () => {
  const server = read('../server.py');
  // The paid speech-to-speech piece is gone: no module, no endpoint, no WebRTC UI.
  assert.equal(fs.existsSync(path.join(root, '..', 'openai_voice.py')), false);
  for (const token of ['OpenAI Live', 'startOpenAILiveVoice', 'RTCPeerConnection',
    '/api/tablet/voice-session', 'request_wingman_task', 'Mute Live', 'toggleOpenAILiveMute'])
    assert.ok(!html.includes(token), token);
  assert.ok(!server.includes('openai_voice'), 'server must not import openai_voice');
  assert.ok(!server.includes('voice-session'), 'server must not route voice-session');
  assert.ok(!main.includes('onPermissionRequest'), 'WebRTC permission grant is gone');
  // What stays: the paired, approval-gated Wingman bridge and its stop control.
  assert.match(server, /tablet_link\._session\(ip, token\)/);
  assert.match(server, /wingman_service\.start\(data\.get\("task", ""\), confirmed=True\)/);
  assert.ok(html.includes('stopWingmanTask'), 'stopWingmanTask');
  assert.match(main, /file:\/\/\/android_asset\/index\.html/);
  // Phone-agent safety rails are untouched.
  assert.match(service, /node\.isPassword\(\)/);
  assert.match(service, /place order/);
  assert.match(service, /approvedRisky/);
});
