export function EmptyState({
  title,
  description,
}: {
  title: string;
  description?: string;
}): JSX.Element {
  return (
    <div className="state state--empty" role="status">
      <p className="state__title">{title}</p>
      {description ? <p className="state__desc">{description}</p> : null}
    </div>
  );
}
