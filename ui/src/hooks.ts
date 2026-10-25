import * as React from 'react';

/** True while the window is narrower than `px` (the design system's layout breakpoints). */
export function useNarrow(px: number): boolean {
  const [narrow, setNarrow] = React.useState(() => window.innerWidth < px);
  React.useEffect(() => {
    const on = () => setNarrow(window.innerWidth < px);
    window.addEventListener('resize', on);
    return () => window.removeEventListener('resize', on);
  }, [px]);
  return narrow;
}
