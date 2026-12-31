import React from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource-variable/playfair-display'
import '@fontsource-variable/source-sans-3'
import App from './App.jsx'
import './style.css'

createRoot(document.getElementById('root')).render(<React.StrictMode><App /></React.StrictMode>)
