/** KATS API transport: same-origin, non-cacheable and CSRF protected.
 *
 * Concurrent identical GET calls are coalesced only while pending. We do
 * not store completed tenant/account data in memory or browser storage.
 */
function cookie(name) {
    return document.cookie.split('; ').find(c => c.startsWith(name + '='))?.split('=').slice(1).join('=') || '';
}
export function csrfToken() {
    return cookie('csrf_access_token');
}
let refreshing = null;
const inflight = new Map();
function validatePath(path) {
    // Caller must pass an application-relative path, never a user-controlled URL.
    if (!path || /^[a-z][a-z0-9+.-]*:/i.test(path) || path.startsWith('/') || path.includes('\\') ||
        path.split('?')[0].split('/').includes('..') || /[\u0000-\u001f]/.test(path)) {
        throw new Error('Invalid API path');
    }
}
async function refreshAccess() {
    if (!refreshing) {
        refreshing = (async () => {
            const token = cookie('csrf_refresh_token');
            if (!token)
                return false;
            try {
                const response = await fetch('/api/v1/auth/refresh', {
                    method: 'POST', credentials: 'same-origin', cache: 'no-store',
                    headers: { 'X-CSRF-TOKEN': token },
                    signal: AbortSignal.timeout(12000)
                });
                return response.ok;
            }
            catch {
                return false;
            }
        })().finally(() => { refreshing = null; });
    }
    return refreshing;
}
// Transient mobile-network faults are retried only for safe reads. Writes,
// payments and account actions are NEVER blindly replayed: doing so can
// duplicate side effects when the first response was lost.
function networkAvailable() {
    return typeof navigator === 'undefined' || navigator.onLine !== false;
}
function retryPause(ms, signal) {
    return new Promise((resolve, reject) => {
        if (signal?.aborted) {
            reject(signal.reason || new DOMException('Request aborted', 'AbortError'));
            return;
        }
        const finish = () => {
            signal?.removeEventListener('abort', aborted);
            resolve();
        };
        const timer = setTimeout(finish, ms);
        function aborted() {
            clearTimeout(timer);
            signal?.removeEventListener('abort', aborted);
            reject(signal.reason || new DOMException('Request aborted', 'AbortError'));
        }
        signal?.addEventListener('abort', aborted, { once: true });
    });
}

async function performApi(path, options, method) {
    // Snapshot the readable CSRF cookie before the request. A login or token
    // refresh may replace it while an older GET is still in flight.
    const accessSessionAtStart = cookie('csrf_access_token');
    const notifySessionExpired = () => {
        inflight.clear();
        window.dispatchEvent(new Event('kats:session-expired'));
    };
    const perform = () => {
        const headers = new Headers(options.headers);
        if (options.body && !(options.body instanceof FormData)) {
            headers.set('Content-Type', 'application/json');
        }
        if (method !== 'GET' && method !== 'HEAD') {
            headers.set('X-CSRF-TOKEN', csrfToken());
        }
        return fetch('/api/v1/' + path, {
            ...options,
            method,
            headers,
            credentials: 'same-origin',
            cache: 'no-store',
            signal: options.signal || AbortSignal.timeout(15000)
        });
    };
    let response;
    const attempts = method === 'GET' ? 3 : 1;
    for (let attempt = 0; attempt < attempts; attempt++) {
        try {
            if (options.signal?.aborted)
                throw options.signal.reason || new DOMException('Request aborted', 'AbortError');
            response = await perform();
            if (response.status === 401 &&
                !['auth/login', 'auth/refresh', 'auth/recover', 'auth/complete-token'].includes(path)) {
                const accessSessionNow = cookie('csrf_access_token');
                if (accessSessionNow !== accessSessionAtStart) {
                    // This response belongs to a request made before a login,
                    // refresh or logout changed the browser session. Never let
                    // its stale 401 invalidate the newer session.
                    if (accessSessionNow) response = await perform();
                } else if (accessSessionAtStart) {
                    if (await refreshAccess()) {
                        response = await perform();
                    } else {
                        const accessSessionAfterRefresh = cookie('csrf_access_token');
                        if (accessSessionAfterRefresh &&
                            accessSessionAfterRefresh !== accessSessionAtStart) {
                            // A fresh login won the race while refresh was in
                            // flight. Retry with that session instead.
                            response = await perform();
                        } else if (accessSessionAfterRefresh === accessSessionAtStart) {
                            notifySessionExpired();
                        }
                        // If the cookie disappeared, logout won the race.
                    }
                } else if (path !== 'auth/me') {
                    // An anonymous auth/me probe is normal on the login and
                    // public pages. It must not broadcast a logout event.
                    notifySessionExpired();
                }
            }
        } catch (reason) {
            if (reason instanceof DOMException && reason.name === 'AbortError')
                throw reason;
            if (attempt + 1 < attempts && networkAvailable() && !options.signal?.aborted) {
                await retryPause(180 * (2 ** attempt), options.signal);
                continue;
            }
            if (!networkAvailable()) {
                throw new Error('You are offline. Reconnect and retry the request.');
            }
            if (reason instanceof DOMException && reason.name === 'TimeoutError')
                throw new Error('Request timed out. Check your connection and retry.');
            throw new Error('Unable to connect. Check your network and try again.');
        }
        // Service unavailable / gateway timeout may be temporary, but do not
        // retry 401/403/409/429 or any financial/other mutation.
        if (attempt + 1 < attempts && [502, 503, 504].includes(response.status)
            && networkAvailable() && !options.signal?.aborted) {
            await retryPause(180 * (2 ** attempt), options.signal);
            continue;
        }
        break;
    }
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
        if (response.status === 429) {
            const error = new Error('Too many requests. Please try again shortly.');
            error.httpStatus = 429;
            throw error;
        }
        const serverMessage = payload?.error?.message;
        const error = new Error(typeof serverMessage === 'string' && serverMessage.length <= 300
            ? serverMessage
            : 'Request failed (' + response.status + ')');
        error.httpStatus = response.status;
        throw error;
    }
    // All dashboard aggregates bypass completed-data caching. A successful
    // account mutation invalidates visible summaries in this browser tab;
    // never optimistic-update a financial total before server acceptance.
    if (method !== 'GET' && method !== 'HEAD' && !path.startsWith('auth/') &&
        typeof window !== 'undefined' && typeof window.dispatchEvent === 'function' &&
        typeof Event !== 'undefined') {
        window.dispatchEvent(new Event('kats:data-updated'));
    }
    return payload;
}
function reportWorkspaceReadError(task) {
    return task.catch(error => {
        // Even when an individual page forgets its error state, the workspace
        // shell can show a visible recovery message for failed private reads.
        if (!(error instanceof DOMException && error.name === 'AbortError')
            && error.httpStatus !== 401
            && typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
            window.dispatchEvent(new Event('kats:workspace-read-error'));
        }
        throw error;
    });
}
export async function api(path, options = {}) {
    validatePath(path);
    const method = (options.method || 'GET').toUpperCase();
    if (method !== 'GET') {
        inflight.clear();
        return performApi(path, options, method);
    }
    // Only coalesce plain GETs; preserve distinct abort signals or headers.
    if (options.signal || options.headers || options.body) {
        return path.startsWith('auth/') ? performApi(path, options, method)
            : reportWorkspaceReadError(performApi(path, options, method));
    }
    const key = path;
    const existing = inflight.get(key);
    if (existing)
        return existing;
    const pending = (path.startsWith('auth/') ? performApi(path, options, method)
        : reportWorkspaceReadError(performApi(path, options, method))).finally(() => {
        if (inflight.get(key) === pending)
            inflight.delete(key);
    });
    inflight.set(key, pending);
    return pending;
}
