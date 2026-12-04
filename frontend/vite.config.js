import { defineConfig } from 'vite'

const api = ['/audit', '/calls', '/violations', '/statistics', '/policies', '/performance', '/health']
export default defineConfig({
  server: { proxy: Object.fromEntries(api.map(path => [path, 'http://127.0.0.1:3000'])) },
})
