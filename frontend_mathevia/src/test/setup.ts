import '@testing-library/jest-dom/vitest'

// jsdom n'implémente pas scrollIntoView (absent aussi en environnement node : tests e2e).
if (typeof Element !== 'undefined') Element.prototype.scrollIntoView = () => {}

// jsdom remplace AbortController/AbortSignal par les siens, alors que `Request` reste celui de Node.
// Le routeur de React Router crée `new Request(url, { signal })` à chaque navigation : Node refuse ce
// signal jsdom (« Expected signal to be an instance of AbortSignal ») et le test de parcours échoue
// sous Node 22. En test uniquement, on ne transmet pas le signal : seule conséquence, une navigation
// interrompue n'annule pas sa requête simulée (MSW).
const NodeRequest = globalThis.Request

globalThis.Request = class extends NodeRequest {
  constructor(input: RequestInfo | URL, init?: RequestInit) {
    super(input, init && { ...init, signal: undefined })
  }
} as typeof Request
