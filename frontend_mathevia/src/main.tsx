import React from 'react'
import ReactDOM from 'react-dom/client'
import 'katex/dist/katex.min.css'
import './index.css'
import { App } from '@/app/App'
import { flags } from '@/shared/lib/featureFlags'

async function bootstrap() {
  // Mocks MSW : permet de développer sans attendre FastAPI (VITE_USE_MOCKS=true ou VITE_DISABLE_AUTH=true)
  if (flags.mocks) {
    const { worker } = await import('@/mocks/browser')
    await worker.start({ onUnhandledRequest: 'bypass' })
  }
  ReactDOM.createRoot(document.getElementById('root')!).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>,
  )
}
void bootstrap()
