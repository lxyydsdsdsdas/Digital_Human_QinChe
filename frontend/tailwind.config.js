/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        'sidebar': '#0a0f2e',
        'main-bg': '#06091f',
        'panel': '#0d1230',
        'panel-border': '#1e2d5a',
        'nav-hover': '#141c40',
        'nav-text': '#e8eeff',
        'nav-icon': '#7080b8',
        'section-text': '#4a5580',
        'input-border': '#1e2d5a',
        'input-text': '#4a5580',
        'user-bubble': '#5b21b6',
        'ai-bubble': '#141c40',
        'accent': '#a78bfa',
        'accent-cyan': '#67e8f9',
        'accent-pink': '#f472b6',
        'space-dark': '#070b1a',
      }
    },
  },
  plugins: [],
}
