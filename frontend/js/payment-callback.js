(() => {
    const apiBase = document.body.dataset.apiBase || '/api';
    const session = window.NEXTSTEP_SESSION.createSession({ apiBase });
    const params = new URLSearchParams(window.location.search);
    const reference = params.get('reference') || params.get('trxref');
    const retry = document.getElementById('retryBtn');
    const referenceEl = document.getElementById('paymentReference');

    const show = (title, message, canRetry = false) => {
        document.getElementById('paymentTitle').textContent = title;
        document.getElementById('paymentMessage').textContent = message;
        retry.hidden = !canRetry;
    };

    const checkStatus = async () => {
        retry.disabled = true;
        show('Checking your payment', 'Please wait while we confirm your payment with Paystack…');
        try {
            const token = session.getAuth()?.access_token;
            const query = new URLSearchParams({ reference });
            const result = await session.requestJson(`${apiBase}/payments/paystack/status?${query}`, {
                credentials: 'same-origin',
                headers: token ? { Authorization: `Bearer ${token}` } : {},
            });
            switch (result.status) {
                case 'fulfilled':
                    show('Payment successful', 'Your subscription payment is confirmed. Open your dashboard to view your plan.');
                    break;
                case 'rejected':
                    show('Payment needs review', 'The payment details did not match your order. Contact support with your reference before paying again.');
                    break;
                case 'failed':
                    show('Payment unsuccessful', 'You can try again from your dashboard. If you were charged, contact support first.', true);
                    break;
                default:
                    show('Waiting for confirmation', 'If you paid, wait a moment and check again before starting another payment.', true);
            }
        } catch (error) {
            const message = error.status === 401 || error.status === 404
                ? 'Sign in with the account you used to pay, then check again.'
                : 'Check again shortly. If you were charged, keep your reference and avoid paying twice.';
            show('Could not confirm payment', message, true);
        } finally {
            retry.disabled = false;
        }
    };

    if (/^[a-f0-9]{32}$/.test(reference || '')) {
        referenceEl.hidden = false;
        referenceEl.textContent = `Order reference: ${reference}`;
        retry.addEventListener('click', checkStatus);
    }
    if (params.get('status') === 'cancelled') {
        show('Checkout cancelled', 'You can try again from your dashboard. If you paid, check the status before retrying.', !referenceEl.hidden);
    } else if (referenceEl.hidden) {
        show('Payment reference missing', 'Check your dashboard or contact support if you completed a payment.');
    } else {
        checkStatus();
    }
})();
