/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#050816',
        panel: '#0F172A',
        'accent-blue': '#00D4FF',
        'accent-purple': '#7C3AED',
        warning: '#F59E0B',
        critical: '#EF4444',
        normal: '#10B981',
        'text-primary': '#E2E8F0',
        'text-muted': '#64748B',
        'border-dim': '#1E293B',
      },
      fontFamily: {
        mono: ['"JetBrains Mono"', '"Fira Code"', 'monospace'],
        display: ['"Orbitron"', 'monospace'],
        body: ['"Inter"', 'sans-serif'],
      },
      animation: {
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'glow': 'glow 2s ease-in-out infinite alternate',
        'scan': 'scan 3s linear infinite',
        'float': 'float 6s ease-in-out infinite',
      },
      keyframes: {
        glow: {
          '0%': { boxShadow: '0 0 5px currentColor' },
          '100%': { boxShadow: '0 0 20px currentColor, 0 0 40px currentColor' },
        },
        scan: {
          '0%': { transform: 'translateY(-100%)' },
          '100%': { transform: 'translateY(100%)' },
        },
        float: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(-10px)' },
        },
      },
      boxShadow: {
        'neon-blue': '0 0 10px #00D4FF, 0 0 20px #00D4FF40',
        'neon-red': '0 0 10px #EF4444, 0 0 20px #EF444440',
        'neon-green': '0 0 10px #10B981, 0 0 20px #10B98140',
        'neon-orange': '0 0 10px #F59E0B, 0 0 20px #F59E0B40',
      },
    },
  },
  plugins: [],
}
