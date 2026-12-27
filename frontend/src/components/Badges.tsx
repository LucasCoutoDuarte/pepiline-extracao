import { CircleCheck, CircleX, TriangleAlert } from "lucide-react";

import { STATUS_LABEL } from "../format";
import type { DocStatus, Severity } from "../types";

const RED = "bg-red-100 text-red-800";
const AMBER = "bg-amber-100 text-amber-900";
const GREEN = "bg-emerald-100 text-emerald-900";

const STATUS = {
  valid: { style: GREEN, Icon: CircleCheck },
  has_warnings: { style: AMBER, Icon: TriangleAlert },
  has_errors: { style: RED, Icon: CircleX },
};

const BASE = "inline-flex items-center gap-1 rounded px-2 py-0.5 text-xs font-semibold whitespace-nowrap";

export function StatusBadge({ status }: { status: DocStatus }) {
  const { style, Icon } = STATUS[status];
  return (
    <span className={`${BASE} ${style}`}>
      <Icon size={13} aria-hidden />
      {STATUS_LABEL[status]}
    </span>
  );
}

export function SeverityBadge({ severity }: { severity: Severity }) {
  return severity === "error" ? (
    <span className={`${BASE} ${RED}`}>Erro</span>
  ) : (
    <span className={`${BASE} ${AMBER}`}>Aviso</span>
  );
}
