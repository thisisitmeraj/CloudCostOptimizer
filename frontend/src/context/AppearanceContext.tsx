import { createContext, useContext, useMemo, useState } from 'react';
import { CssBaseline, ThemeProvider } from '@mui/material';
import { createAppTheme } from '../theme';

type Mode = 'light' | 'dark';
const AppearanceContext = createContext<{ mode: Mode; toggle: () => void }>({ mode: 'light', toggle: () => {} });

export function AppearanceProvider({ children }: { children: React.ReactNode }) {
  const [mode, setMode] = useState<Mode>(() => {
    const stored = localStorage.getItem('cco.theme');
    return stored === 'light' || stored === 'dark' ? stored
      : window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  });
  const theme = useMemo(() => createAppTheme(mode), [mode]);
  const toggle = () => setMode((current) => {
    const next = current === 'dark' ? 'light' : 'dark';
    localStorage.setItem('cco.theme', next);
    return next;
  });
  return <AppearanceContext.Provider value={{ mode, toggle }}>
    <ThemeProvider theme={theme}><CssBaseline />{children}</ThemeProvider>
  </AppearanceContext.Provider>;
}

export const useAppearance = () => useContext(AppearanceContext);
