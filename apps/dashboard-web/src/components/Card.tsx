import type { ReactNode } from 'react';

export function Card({
  title,
  children,
  className,
}: {
  title?: string;
  children?: ReactNode;
  className?: string;
}): JSX.Element {
  return (
    <article className={`card${className ? ` ${className}` : ''}`}>
      {title ? <h3 className="card__title">{title}</h3> : null}
      {children}
    </article>
  );
}
