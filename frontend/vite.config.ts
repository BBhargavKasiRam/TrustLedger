import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const normalizeUrl = (raw?: string): string =>
  (raw || '').trim().replace(/^["']|["']$/g, '').replace(/\/+$/, '').replace(/\/api$/, '')

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  // Load environment variables strictly from frontend/.env and process.env
  const envFrontend = loadEnv(mode, process.cwd(), '')

  // Consolidate candidate backend URLs in order of precedence
  const rawBackendUrl = normalizeUrl(
    process.env.VITE_BACKEND_URL ||
    process.env.BACKEND_URL ||
    process.env.VITE_API_URL ||
    process.env.API_URL ||
    envFrontend.VITE_BACKEND_URL ||
    envFrontend.BACKEND_URL ||
    envFrontend.VITE_API_URL ||
    envFrontend.API_URL
  )

  const rawFrontendUrl = normalizeUrl(
    process.env.VITE_FRONTEND_URL ||
    process.env.FRONTEND_URL ||
    envFrontend.VITE_FRONTEND_URL ||
    envFrontend.FRONTEND_URL
  )

  let serverHost: string | undefined
  let serverPort = 5173
  if (rawFrontendUrl) {
    try {
      const parsed = new URL(rawFrontendUrl)
      if (parsed.hostname && parsed.hostname !== '127.0.0.1' && parsed.hostname !== 'localhost') {
        serverHost = parsed.hostname
      }
      if (parsed.port) serverPort = Number(parsed.port)
    } catch {
      // Ignore malformed FRONTEND_URL and retain default Vite dev port
    }
  }

  const proxyTarget = rawBackendUrl || 'http://127.0.0.1:8000'
  console.log(`[Vite Config] Resolved target BACKEND_URL: "${rawBackendUrl || '(local proxy /api)'}", FRONTEND_URL: "${rawFrontendUrl || `http://${serverHost || '127.0.0.1'}:${serverPort}`}"`)

  return {
    plugins: [
      react(),
      tailwindcss(),
    ],
    // Expose FRONTEND_, BACKEND_, and API_ prefixed variables to client bundle
    envPrefix: ['VITE_', 'BACKEND_', 'API_', 'FRONTEND_'],
    define: {
      'import.meta.env.BACKEND_URL': JSON.stringify(rawBackendUrl),
      'import.meta.env.VITE_BACKEND_URL': JSON.stringify(rawBackendUrl),
      'import.meta.env.VITE_API_URL': JSON.stringify(rawBackendUrl),
      'import.meta.env.API_URL': JSON.stringify(rawBackendUrl),
      'import.meta.env.FRONTEND_URL': JSON.stringify(rawFrontendUrl),
      'import.meta.env.VITE_FRONTEND_URL': JSON.stringify(rawFrontendUrl),
      '__BACKEND_URL__': JSON.stringify(rawBackendUrl),
      '__FRONTEND_URL__': JSON.stringify(rawFrontendUrl),
    },
    server: {
      ...(serverHost ? { host: serverHost } : {}),
      port: serverPort,
      proxy: {
        '/api': {
          target: proxyTarget,
          changeOrigin: true,
        },
        '/static': {
          target: proxyTarget,
          changeOrigin: true,
        }
      }
    }
  }
})
