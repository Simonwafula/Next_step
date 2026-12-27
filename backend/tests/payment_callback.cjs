// Run the real callback script against a small DOM and an isolated status API.
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const vm = require('node:vm');
const script = readFileSync(join(__dirname, '../../frontend/js/payment-callback.js'), 'utf8');
const ref = 'a'.repeat(32);

async function visit(search, ...states) {
    const elements = {
        paymentTitle: {},
        paymentMessage: {},
        paymentReference: { hidden: true },
        retryBtn: { hidden: true, addEventListener(event, fn) { this[event] = fn; } },
    };
    const calls = [];
    const session = {
        getAuth: () => ({ access_token: 'synthetic' }),
        async requestJson(url, options) {
            calls.push([url, options.headers.Authorization]);
            const status = states.shift();
            if (status === 401) throw Object.assign(new Error(), { status });
            return { status };
        },
    };
    vm.runInNewContext(script, {
        URLSearchParams,
        document: { body: { dataset: {} }, getElementById: id => elements[id] },
        window: { location: { search }, NEXTSTEP_SESSION: { createSession: () => session } },
    });
    await new Promise(resolve => setImmediate(resolve));
    return { ...elements, calls };
}

(async () => {
    for (const [query, title] of [
        ['?status=success', 'Payment reference missing'],
        ['?reference=bad', 'Payment reference missing'],
        [`?status=cancelled&reference=${ref}`, 'Checkout cancelled'],
    ]) {
        const result = await visit(query);
        assert.equal(result.paymentTitle.textContent, title);
        assert.equal(result.calls.length, 0);
    }
    for (const [state, title] of [
        ['pending', 'Waiting for confirmation'],
        ['failed', 'Payment unsuccessful'],
        [401, 'Could not confirm payment'],
    ]) {
        const result = await visit(`?reference=${ref}&status=success`, state, 'fulfilled');
        assert.equal(result.paymentTitle.textContent, title);
        assert.deepEqual(result.calls, [[`/api/payments/paystack/status?reference=${ref}`, 'Bearer synthetic']]);
        assert.equal(result.retryBtn.hidden, false);
        await result.retryBtn.click();
        assert.equal(result.paymentTitle.textContent, 'Payment successful');
        assert.equal(result.retryBtn.hidden, true);
        assert.equal(result.calls.length, 2);
    }
    const rejected = await visit(`?trxref=${ref}`, 'rejected');
    assert.equal(rejected.paymentTitle.textContent, 'Payment needs review');
    assert.equal(rejected.retryBtn.hidden, true);
    console.log('Payment callback checks passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
