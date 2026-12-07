export function ErrorState({
  title = 'Something went wrong',
  message,
}: {
  title?: string;
  message?: string;
}): JSX.Element {
  return (
    <div className="state state--error" role="alert">
      <p className="state__title">{title}</p>
      {message ? <p className="state__desc">{message}</p> : null}
    </div>
  );
}
