import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { HashRouter } from "react-router-dom"
import { Toaster } from "sonner";
import './index.css'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <HashRouter>
      <App />
      <Toaster
        className="soulspace-toaster"
        richColors
        position="bottom-right"
        toastOptions={{
          classNames: {
            success: "toast-success",
            error: "toast-error",
            warning: "toast-warning",
          },
        }}
      />
    </HashRouter>
  </StrictMode>,
)
