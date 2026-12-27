import type { ReactNode } from "react";

import { formatDate, formatMoney, formatNumber, PARAMETER_STATUS_LABEL } from "../format";
import type { DocumentDetail, Inconsistency, Severity } from "../types";

const MARK: Record<Severity, string> = {
  error: "bg-red-50 text-red-900 shadow-[inset_3px_0_0_var(--color-red-600)]",
  warning: "bg-amber-50 text-amber-950 shadow-[inset_3px_0_0_var(--color-amber-500)]",
};

/** Dado o caminho de um campo (ex.: `items[1].total_price`), devolve o destaque dele. */
type Marker = (field: string) => string;

function createMarker(issues: Inconsistency[]): Marker {
  return (field) => {
    const found = issues.filter((issue) => issue.field === field);
    if (found.length === 0) return "";
    return MARK[found.some((issue) => issue.severity === "error") ? "error" : "warning"];
  };
}

function Section({ title, className = "", children }: { title: string; className?: string; children: ReactNode }) {
  return (
    <section className={className}>
      <h3 className="mb-2 px-3 text-sm font-semibold text-teal-900">{title}</h3>
      {children}
    </section>
  );
}

type Row = [label: string, field: string, value: string | null];

function Fields({ rows, mark }: { rows: Row[]; mark: Marker }) {
  return (
    <dl className="grid gap-x-4 sm:grid-cols-2">
      {rows.map(([label, field, value]) => (
        <div key={field} className={`min-w-0 rounded-sm px-3 py-2 ${mark(field)}`}>
          <dt className="text-xs text-stone-600">{label}</dt>
          <dd className="text-sm font-medium break-words">{value || <Missing />}</dd>
        </div>
      ))}
    </dl>
  );
}

const Missing = () => <span className="font-normal text-stone-500">Não informado</span>;

interface Cell {
  value: ReactNode;
  field?: string;
}

function DataTable(props: {
  columns: string[];
  numericFrom?: number;
  rows: { field: string; cells: Cell[] }[];
  mark: Marker;
}) {
  const { columns, numericFrom = Infinity, rows, mark } = props;
  const align = (index: number) => (index >= numericFrom ? "text-right tabular-nums" : "text-left");
  if (rows.length === 0) return <p className="px-3 text-sm"><Missing /></p>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="border-b border-stone-200 text-xs text-stone-600">
          <tr>
            {columns.map((column, index) => (
              <th key={column} scope="col" className={`px-3 py-2 font-medium ${align(index)}`}>
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-stone-100">
          {rows.map((row) => (
            <tr key={row.field} className={mark(row.field)}>
              {row.cells.map(({ value, field }, index) => (
                <td key={index} className={`px-3 py-2 ${align(index)} ${field ? mark(field) : ""}`}>
                  {value ?? <Missing />}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TextList({ items }: { items: string[] }) {
  if (items.length === 0) return <p className="px-3 text-sm"><Missing /></p>;
  return (
    <ul className="list-disc space-y-1 pr-3 pl-7 text-sm">
      {items.map((item, index) => (
        <li key={index}>{item}</li>
      ))}
    </ul>
  );
}

export function StructuredData({ document }: { document: DocumentDetail }) {
  const mark = createMarker(document.inconsistencies);

  if (document.doc_type === "invoice") {
    const data = document.raw_json;
    const money = (value: number | null) => formatMoney(value, data.currency);
    return (
      <div className="space-y-6">
        <Section title="Dados da nota">
          <Fields
            mark={mark}
            rows={[
              ["Número", "document_number", data.document_number],
              ["Data de emissão", "issue_date", formatDate(data.issue_date)],
              ["Emitente", "issuer_name", data.issuer_name],
              ["CPF/CNPJ do emitente", "issuer_tax_id", data.issuer_tax_id],
              ["Destinatário", "recipient_name", data.recipient_name],
              ["CPF/CNPJ do destinatário", "recipient_tax_id", data.recipient_tax_id],
            ]}
          />
        </Section>
        <Section title="Itens">
          <DataTable
            mark={mark}
            numericFrom={1}
            columns={["Descrição", "Qtd.", "Preço unit.", "Total"]}
            rows={data.items.map((item, index) => ({
              field: `items[${index}]`,
              cells: [
                { value: item.description },
                { value: formatNumber(item.quantity) },
                { value: money(item.unit_price) },
                { value: money(item.total_price), field: `items[${index}].total_price` },
              ],
            }))}
          />
        </Section>
        <Section title="Totais">
          <Fields
            mark={mark}
            rows={[
              ["Subtotal", "subtotal", money(data.subtotal)],
              ["Impostos", "taxes", money(data.taxes)],
              ["Valor total", "total_amount", money(data.total_amount)],
              ["Moeda", "currency", data.currency],
            ]}
          />
        </Section>
      </div>
    );
  }

  if (document.doc_type === "contract") {
    const data = document.raw_json;
    return (
      <div className="space-y-6">
        <Section title="Dados do contrato">
          <Fields
            mark={mark}
            rows={[
              ["Título", "title", data.title],
              ["Código", "contract_code", data.contract_code],
              ["Início", "start_date", formatDate(data.start_date)],
              ["Término", "end_date", formatDate(data.end_date)],
              ["Valor total", "total_value", formatMoney(data.total_value, data.currency)],
              ["Moeda", "currency", data.currency],
              ["Condições de pagamento", "payment_terms", data.payment_terms],
            ]}
          />
        </Section>
        <Section title="Partes" className={mark("parties") && `rounded-sm py-2 ${mark("parties")}`}>
          <DataTable
            mark={mark}
            columns={["Nome", "Papel", "CPF/CNPJ"]}
            rows={data.parties.map((party, index) => ({
              field: `parties[${index}]`,
              cells: [{ value: party.name }, { value: party.role }, { value: party.tax_id }],
            }))}
          />
        </Section>
        <Section title="Obrigações">
          <TextList items={data.obligations} />
        </Section>
        <Section title="Rescisão">
          <TextList items={data.termination_clauses} />
        </Section>
      </div>
    );
  }

  const data = document.raw_json;
  return (
    <div className="space-y-6">
      <Section title="Dados do laudo">
        <Fields
          mark={mark}
          rows={[
            ["Código", "report_code", data.report_code],
            ["Data de emissão", "issue_date", formatDate(data.issue_date)],
            ["Responsável técnico", "responsible_name", data.responsible_name],
            ["Registro profissional", "responsible_registration", data.responsible_registration],
            ["Objeto", "subject", data.subject],
          ]}
        />
      </Section>
      <Section title="Parâmetros">
        <DataTable
          mark={mark}
          columns={["Parâmetro", "Resultado", "Limite", "Situação no laudo"]}
          rows={data.parameters.map((parameter, index) => ({
            field: `parameters[${index}]`,
            cells: [
              { value: parameter.name },
              { value: [parameter.measured_value, parameter.unit].filter(Boolean).join(" ") },
              { value: parameter.reference_limit },
              { value: PARAMETER_STATUS_LABEL[parameter.status] },
            ],
          }))}
        />
      </Section>
      <Section title="Conclusão">
        <p className={`rounded-sm px-3 py-2 text-sm ${mark("conclusion")}`}>
          {data.conclusion || <Missing />}
        </p>
      </Section>
    </div>
  );
}
