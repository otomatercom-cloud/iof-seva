import type { StatusId } from "./types";

const PENDING: StatusId[] = ["pending_judiciary", "pending_sponsor", "pending_indian_authority", "pending_police", "pending_medical"];

/** Mirror of the approved transition matrix enforced by Odoo (ALLOWED in models/case.py). */
export function nextStatuses(from: StatusId, isPresident: boolean): StatusId[] {
  if (from === "open_new") return ["inprogress_iof", ...PENDING];
  if (from === "inprogress_iof") return [...PENDING, "completed"];
  if (from === "completed") return ["closed_finance", "inprogress_iof"];
  if (from === "closed_finance") return isPresident ? ["inprogress_iof"] : [];
  return [...PENDING.filter((p) => p !== from), "inprogress_iof", "completed"];
}

/** The usual next step shown as a one-click button. */
export const QUICK: Partial<Record<StatusId, { to: StatusId; label: string }[]>> = {
  open_new: [{ to: "inprogress_iof", label: "Start work" }],
  inprogress_iof: [{ to: "pending_sponsor", label: "Waiting sponsor" }, { to: "pending_judiciary", label: "Waiting judiciary" }, { to: "completed", label: "Mark completed" }],
  completed: [{ to: "closed_finance", label: "Close case" }],
};
