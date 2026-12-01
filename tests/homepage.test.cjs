// Offline homepage regressions. Assisted-by: Briar.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {test} = require('node:test');
const html = fs.readFileSync('docs/index.html', 'utf8');
const source = html.slice(html.indexOf('class AudioNewsApp'), html.indexOf('// Initialize app when DOM is ready'));

function fixture({url = 'https://audionews.uk/en_GB/audio/news_digest_ai_2026_11_30.mp3', feedOK = true, audioOK = true, size = '4026765'} = {}) {
    const calls = [];
    const App = vm.runInNewContext(source + '; AudioNewsApp', {
        URL, console,
        window: {location: {href: 'https://audionews.uk/', origin: 'https://audionews.uk'}},
        DOMParser: class {
            parseFromString() {
                return {querySelector: selector => selector === 'item enclosure' && url ? {getAttribute: () => url} : null};
            }
        },
        fetch: async (path, options) => {
            calls.push([path, options]);
            return options.method === 'HEAD'
                ? {ok: audioOK, headers: {get: () => size}}
                : {ok: feedOK, text: async () => '<rss/>'};
        },
    });
    const app = Object.create(App.prototype);
    const config = JSON.parse(fs.readFileSync('docs/config/languages/en_GB.json', 'utf8'));
    app.languages = {en_GB: config, bella: config};
    return {app, calls};
}

test('homepage uses the published episode rather than the current date', async () => {
    const {app, calls} = fixture();
    const content = await app.generateContent('en_GB');
    assert.match(content, /src="\/en_GB\/audio\/news_digest_ai_2026_11_30.mp3\?v=4026765"/);
    assert.match(content, /datetime="2026-11-30"/);
    assert.equal(calls[1][1].method, 'HEAD');
});

for (const [name, options] of Object.entries({
    'missing feed': {feedOK: false},
    'no enclosure': {url: null},
    'missing audio': {audioOK: false},
    'empty audio': {size: '0'},
    'foreign audio': {url: 'https://other.example/en_GB/audio/news_digest_ai_2026_11_30.mp3'},
    'wrong edition': {url: 'https://audionews.uk/bella/audio/news_digest_ai_2026_11_30.mp3'},
})) {
    test(`homepage refuses a player for ${name}`, async () => {
        await assert.rejects(fixture(options).app.generateContent('en_GB'));
    });
}

test('Bella is a published edition, not coming soon', async () => {
    const {app} = fixture({url: 'https://audionews.uk/bella/audio/news_digest_ai_2026_11_30.mp3'});
    assert.match(await app.generateContent('bella'), /src="\/bella\/audio\//);
});
