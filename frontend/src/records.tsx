import React from "react";
import { Empty } from "./components";
import { date, type Entry } from "./services";
export function Document({ value }: { value: unknown }) {
  if (value === null || value === undefined) return <em>Unavailable</em>;
  if (Array.isArray(value))
    return (
      <ul>
        {value.map((v, i) => (
          <li key={i}>
            <Document value={v} />
          </li>
        ))}
      </ul>
    );
  if (typeof value === "object")
    return (
      <dl>
        {Object.entries(value).map(([k, v]) => (
          <React.Fragment key={k}>
            <dt>{k.replaceAll("_", " ")}</dt>
            <dd>
              <Document value={v} />
            </dd>
          </React.Fragment>
        ))}
      </dl>
    );
  if (typeof value === "string" && value.startsWith("https://"))
    return (
      <a href={value} target="_blank" rel="noreferrer">
        {value}
      </a>
    );
  return <>{String(value)}</>;
}
export function Records({ items, zone }: { items: Entry[]; zone: string }) {
  return items.length ? (
    <div className="records">
      {items.map((r) => (
        <details key={r.id}>
          <summary>
            <span>
              {String(
                r.payload.name ??
                  r.payload.topic ??
                  r.payload.action ??
                  r.payload.recommendation ??
                  r.payload.variable ??
                  r.payload.from ??
                  (r.version
                    ? `Style profile v${r.version}`
                    : "Evidence record"),
              )}
            </span>
            <small>{date(r.created_at, zone)}</small>
          </summary>
          <Document value={r.payload} />
        </details>
      ))}
    </div>
  ) : (
    <Empty
      title="No records yet"
      body="Results will appear here when this stage has executed."
    />
  );
}
