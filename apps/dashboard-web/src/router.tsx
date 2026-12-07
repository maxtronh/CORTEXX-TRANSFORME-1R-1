import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { Shell } from './layout/Shell';
import { Overview } from './pages/Overview';
import { ComingSoon } from './pages/ComingSoon';
import { NotFound } from './pages/NotFound';
import { navItems } from './nav';

export function AppRouter(): JSX.Element {
  return (
    <BrowserRouter>
      <Shell>
        <Routes>
          <Route path="/" element={<Overview />} />
          {navItems
            .filter((item) => item.path !== '/')
            .map((item) => (
              <Route
                key={item.path}
                path={item.path}
                element={<ComingSoon title={item.label} />}
              />
            ))}
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Shell>
    </BrowserRouter>
  );
}
