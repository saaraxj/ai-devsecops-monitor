import { mergeConfig } from 'vite'
import base from './vite.config'

// Standalone builds use same-origin APIs and must not consume local .env files.
export default mergeConfig(base, { envDir: false })
