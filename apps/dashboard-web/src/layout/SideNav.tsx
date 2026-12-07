import { NavLink } from 'react-router-dom';
import { navItems } from '../nav';

export function SideNav(): JSX.Element {
  return (
    <nav className="sidenav" aria-label="Primary navigation">
      <div className="sidenav__brand">
        <span className="sidenav__mark" aria-hidden="true" />
        <span className="sidenav__name">CORTEXX</span>
        <span className="sidenav__sub">Scientific Dashboard</span>
      </div>
      <ul className="sidenav__list">
        {navItems.map((item) => (
          <li key={item.path}>
            <NavLink
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                `sidenav__link${isActive ? ' sidenav__link--active' : ''}`
              }
            >
              <span className="sidenav__label">{item.label}</span>
              {!item.ready && (
                <span className="sidenav__badge" aria-label="coming in a later milestone">
                  M1
                </span>
              )}
            </NavLink>
          </li>
        ))}
      </ul>
      <p className="sidenav__footer">Offline · no scientific engine connected (M1)</p>
    </nav>
  );
}
