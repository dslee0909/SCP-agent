export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        void: '#050816',
        panel: '#0F172A',
        cyan: '#00D4FF',
        violet: '#7C3AED',
        warning: '#F59E0B',
        critical: '#EF4444',
        normal: '#10B981',
        text: '#E2E8F0',
      },
      boxShadow: {
        glow: '0 0 28px rgba(0, 212, 255, 0.22)',
        danger: '0 0 34px rgba(239, 68, 68, 0.30)',
      },
      fontFamily: {
        display: ['Inter', 'Pretendard', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Consolas', 'monospace'],
      },
    },
  },
  plugins: [],
};
