import { createTheme } from '@mui/material/styles';

export const createAppTheme = (mode: 'light' | 'dark') => createTheme({
  palette: {
    mode,
    primary: { main: mode === 'dark' ? '#9CA7FF' : '#4F46E5' },
    secondary: { main: mode === 'dark' ? '#5EEAD4' : '#087E8B' },
    info: { main: mode === 'dark' ? '#67E8F9' : '#087E8B' },
    background: mode === 'dark' ? { default: '#0B1020', paper: '#141B2D' } : { default: '#F5F7FC', paper: '#FFFFFF' },
    text: mode === 'dark' ? { primary: '#F3F6FF', secondary: '#A8B3CB' } : { primary: '#17213A', secondary: '#5D6981' },
    divider: mode === 'dark' ? '#29334B' : '#E2E7F0',
  },
  typography: {
    fontFamily: 'Inter, Roboto, Helvetica, Arial, sans-serif',
    h4: { fontSize: '1.75rem', fontWeight: 700, letterSpacing: '-0.025em' },
    h6: { fontSize: '1.05rem', fontWeight: 650 },
    button: { textTransform: 'none', fontWeight: 650 },
  },
  shape: { borderRadius: 12 },
  components: {
    MuiCssBaseline: { styleOverrides: {
      body: { minWidth: 320 },
      '@media (prefers-reduced-motion: reduce)': {
        '*, *::before, *::after': { animationDuration: '0.01ms !important', transitionDuration: '0.01ms !important' },
      },
    } },
    MuiCard: { styleOverrides: { root: {
      border: `1px solid ${mode === 'dark' ? '#29334B' : '#E2E7F0'}`,
      boxShadow: mode === 'dark' ? '0 10px 30px rgba(0,0,0,.12)' : '0 8px 28px rgba(35,55,100,.05)',
      backgroundImage: 'none',
    } } },
    MuiButton: { defaultProps: { disableElevation: true }, styleOverrides: { root: { borderRadius: 9 } } },
    MuiTableCell: { styleOverrides: { head: { fontWeight: 700, color: mode === 'dark' ? '#C6D0E5' : '#40506D' } } },
  },
});
