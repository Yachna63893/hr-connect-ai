/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'sans-serif'],
      },
      colors: {
        navy: {
          950: '#070D1A',
          900: '#0F172A',
          800: '#1E293B',
          700: '#334155',
        },
        violet: {
          brand: '#6D28D9',
          bright: '#7C3AED',
        },
      },
    },
  },
  plugins: [],
};
