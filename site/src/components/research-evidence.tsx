import type { ReactNode } from "react";

type Evidence = {
  id: string;
  title: string;
  result: string;
  scope: string;
  figure: { src: string; width: number; height: number; alt: string };
  table: { caption: string; columns: string[]; rows: string[][] };
} & (
  | { report: string; data: string; followUp?: Link; references?: never }
  | { references: Link[]; report?: never; data?: never; followUp?: never }
);

type Link = { url: string; label: string };

export function ResearchEvidence({ evidence, heading: Heading, children }: {
  evidence: Evidence;
  heading: "h4" | "h5";
  children?: ReactNode;
}) {
  const { id, title, result, scope, figure, table, report, data, followUp, references } = evidence;

  return (
    <section id={id} aria-labelledby={`${id}-title`} style={{ scrollMarginTop: 88 }}>
      <Heading id={`${id}-title`}>{title}</Heading>
      <p>{result}</p>
      {children ?? <a href={figure.src} aria-label={`Open the full-size figure for ${title}`}>
        <img src={figure.src} width={figure.width} height={figure.height} alt={figure.alt}
          loading="lazy" style={{ display: "block", width: "100%", height: "auto" }} />
      </a>}
      <p>{scope}</p>
      <div style={{ overflowX: "auto", maxWidth: "100%" }}>
        <table style={{ width: "100%", fontVariantNumeric: "tabular-nums" }}>
          <caption>{table.caption}</caption>
          <thead><tr>{table.columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr></thead>
          <tbody>
            {table.rows.map(([label, ...values], index) => (
              <tr key={`${label}:${index}`}><th scope="row">{label}</th>
                {values.map((value, index) => <td key={table.columns[index + 1]}>{value}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {references ? (
        <ul>
          {references.map(({ url, label }) => (
            <li key={url}><a href={url}>{label}</a></li>
          ))}
        </ul>
      ) : (
        <p><a href={report}>Methods and replay</a>{" · "}<a href={data}>Download results</a>{followUp && <>{" · "}<a href={followUp.url}>{followUp.label}</a></>}</p>
      )}
    </section>
  );
}
