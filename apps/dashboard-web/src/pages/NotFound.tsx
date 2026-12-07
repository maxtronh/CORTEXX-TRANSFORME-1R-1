import { Link } from 'react-router-dom';

export function NotFound(): JSX.Element {
  return (
    <section aria-labelledby="not-found-title" className="page">
      <header className="page__header">
        <p className="page__kicker">404</p>
        <h2 id="not-found-title">Page not found</h2>
        <p className="page__lede">The requested route does not exist in this dashboard.</p>
      </header>
      <Link className="button" to="/">
        Back to Overview
      </Link>
    </section>
  );
}
