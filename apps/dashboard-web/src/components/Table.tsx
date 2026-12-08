import type { ReactNode } from 'react';

export interface TableRow {
  cells: ReactNode[];
  /** Render the first cell as a row header (`<th scope="row">`). */
  rowHeader?: boolean;
  /** Stable key; defaults to positional index. */
  key?: string;
}

export function Table({
  caption,
  headers,
  rows,
  children,
}: {
  caption?: string;
  headers?: string[];
  rows?: TableRow[];
  children?: ReactNode;
}): JSX.Element {
  const captionLabel = caption?.trim() || 'Scrollable data table';
  return (
    <div
      className="table-scroll"
      role="region"
      aria-label={captionLabel}
      tabIndex={0}
    >
      <table className="table">
        {caption?.trim() ? <caption className="table__caption">{caption}</caption> : null}
        {headers ? (
          <thead>
            <tr>
              {headers.map((h, i) => (
                <th key={`h-${i}-${h}`} scope="col">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
        ) : null}
        <tbody>
          {rows
            ? rows.map((row, i) => (
                <tr key={row.key ?? `row-${i}`}>
                  {row.cells.map((cell, j) =>
                    row.rowHeader && j === 0 ? (
                      <th key={`c-${i}-${j}`} scope="row">
                        {cell}
                      </th>
                    ) : (
                      <td key={`c-${i}-${j}`}>{cell}</td>
                    ),
                  )}
                </tr>
              ))
            : children}
        </tbody>
      </table>
    </div>
  );
}
