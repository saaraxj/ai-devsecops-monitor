import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import { initializeDesktopPreferences } from './services/desktopApi'
import './styles.css'
import './spectrum.css'

void initializeDesktopPreferences().finally(() => {
  createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
})
