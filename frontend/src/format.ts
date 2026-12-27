import type { DocStatus, DocType, ParameterStatus } from "./types";

export const DOC_TYPE_LABEL: Record<DocType, string> = {
  invoice: "Nota Fiscal",
  contract: "Contrato",
  technical_report: "Laudo",
};

export const STATUS_LABEL: Record<DocStatus, string> = {
  valid: "Válido",
  has_warnings: "Com avisos",
  has_errors: "Com erros",
};

export const PARAMETER_STATUS_LABEL: Record<ParameterStatus, string> = {
  within_limit: "Dentro do limite",
  out_of_limit: "Fora do limite",
  not_evaluated: "Não avaliado",
};

export const formatDateTime = (iso: string) =>
  new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });

/** Datas sem hora são formatadas como texto para não mudar de dia pelo fuso. */
export const formatDate = (iso: string | null) => iso && iso.split("-").reverse().join("/");

export const formatNumber = (value: number) =>
  value.toLocaleString("pt-BR", { maximumFractionDigits: 6 });

export function formatMoney(value: number | null, currency: string | null): string | null {
  if (value === null) return null;
  try {
    return value.toLocaleString("pt-BR", { style: "currency", currency: currency ?? "BRL" });
  } catch {
    // Código de moeda fora do padrão ISO 4217.
    return `${currency} ${value.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}`;
  }
}

export const formatBytes = (bytes: number) =>
  bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / 1024 / 1024).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} MB`;
