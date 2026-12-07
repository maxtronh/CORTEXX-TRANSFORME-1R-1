export function ComingSoon({ title }: { title: string }): JSX.Element {
  return (
    <section aria-labelledby="coming-soon-title" className="page">
      <header className="page__header">
        <p className="page__kicker">Reserved · not in M1</p>
        <h2 id="coming-soon-title">{title}</h2>
      </header>
      <div className="notice" role="status">
        <strong>Coming in a later milestone.</strong> This section is reserved; no data,
        scientific results, or controls are shown here. The M1 foundation only provides
        the navigation shell.
      </div>
    </section>
  );
}
