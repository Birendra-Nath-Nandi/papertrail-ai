import type { ProcessingStatus } from "../types/api";
import { statusLabel } from "../utils/format";

export function StatusBadge({ status }: { status: ProcessingStatus }) {
  return (
    <span className={`status-badge status-${status}`}>
      <span className="status-dot" aria-hidden="true" />
      {statusLabel(status)}
    </span>
  );
}
