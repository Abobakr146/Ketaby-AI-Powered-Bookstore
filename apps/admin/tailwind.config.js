/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        paper: '#F5F0E6',
        'paper-deep': '#EDE5D6',
        surface: '#FCFAF5',
        ink: '#26231D',
        'ink-soft': '#5A5347',
        'ink-mute': '#8A8072',
        line: '#DBD1BF',
        forest: '#2F4A3C',
        'forest-deep': '#243A2E',
        moss: '#1E2922',
        brass: '#D8BD8A',
        oxblood: '#7B3E34',
      },
      fontFamily: {
        sans: ['DM Sans', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
        serif: ['Fraunces', 'Georgia', 'Times New Roman', 'serif'],
        reading: ['Newsreader', 'Georgia', 'serif'],
      },
      boxShadow: {
        soft: '0 14px 34px -22px rgba(38, 35, 29, 0.45), 0 2px 6px rgba(38, 35, 29, 0.06)',
      },
    },
  },
  plugins: [],
};
