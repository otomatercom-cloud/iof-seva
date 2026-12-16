"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { USE_ODOO } from "@/lib/config";
import { odoo } from "@/lib/odoo-client";
import type { Case } from "@/lib/types";
import { ArrowLeft, BellRing, Check, CalendarClock, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge, EmptyState } from "@/components/ui/card";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { Modal } from "@/components/ui/dialog";
import { useToast } from "@/components/ui/toast";
import { AssignmentBadge, PriorityBadge, StatusBadge } from "@/components/common/badges";
import { CaseDetailsTabs } from "@/components/cases/case-details-tabs";
import { useCurrentUser, useStore } from "@/lib/store";
import { canUpdate } from "@/lib/permissions";
import { fmtDate } from "@/lib/utils";
import { visibleCases } from "@/lib/permissions";
import { STATUSES, statusById } from "@/lib/reference-data";
import { QUICK, nextStatuses } from "@/lib/status-flow";
import type { StatusId } from "@/lib/types";

export default function CaseDetailPage() {
  const { id } = useParams<{ id: string }>();
  const me = useCurrentUser()!;
  const all = useStore((s) => s.cases);
  const updateStatus = useStore((s) => s.updateStatus);
  const addTimeline = useStore((s) => s.addTimeline);
  const setFollowup = useStore((s) => s.setFollowup);
  const completeFollowup = useStore((s) => s.completeFollowup);
  const { toast } = useToast();
  const c = USE_ODOO ? all.find((x) => x.id === id) : visibleCases(me, all).find((x) => x.id === id);
  const [loaded, setLoaded] = useState(!USE_ODOO);
  useEffect(() => {
    if (!USE_ODOO) return;
    const st = useStore.getState(); st.setOpenCase(id);
    odoo<Case>("get_case", id).then((x) => st.cacheCase(x)).catch(() => {}).finally(() => setLoaded(true));
    return () => useStore.getState().setOpenCase(null);
  }, [id]);
  const [st, setSt] = useState(false);
  const [newStatus, setNewStatus] = useState<StatusId | "">("");
  const [note, setNote] = useState("");
  const [fu, setFu] = useState(false);
  const [fuText, setFuText] = useState("");
  const [fuDate, setFuDate] = useState("");
  const [fuBusy, setFuBusy] = useState(false);

  if (!c && !loaded) return <div className="h-64 animate-pulse rounded-xl bg-brand-50" />;
  if (!c) return <EmptyState title="Case not found or not accessible" description="It may not exist, or your role does not permit viewing it." action={<Link href="/cases" className="text-sm font-medium text-brand">Back to all cases</Link>} />;
  const can = canUpdate(me, c);

  return (
    <div>
      <Link href="/cases" className="mb-3 inline-flex items-center gap-1.5 text-[13px] font-medium text-muted hover:text-ink"><ArrowLeft className="size-4" /> All cases</Link>
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="mb-2 flex flex-wrap items-center gap-2"><span className="font-display text-sm font-bold text-brand-dark tabular">{c.caseNo}</span><StatusBadge status={c.status} /><PriorityBadge priority={c.priority} /><AssignmentBadge state={c.assignment} />{c.source === "excel" && <Badge tone="slate">From Excel register</Badge>}</div>
          <h1 className="text-2xl font-bold leading-tight">{c.name}</h1>
          <p className="mt-1 text-sm text-muted">{c.victimName ? `${c.victimName} · ` : ""}{c.regionKSA || "KSA"} → {[c.districtIndia, c.stateIndia].filter(Boolean).join(", ") || "India"}</p>
        </div>
        {can && <div className="flex flex-wrap gap-2"><Button variant="outline" onClick={() => { setFuDate(c.followupDate ?? ""); setFu(true); }}><CalendarClock /> Follow-up</Button><Button onClick={() => { setNewStatus(c.status); setSt(true); }}><RefreshCw /> Update status</Button></div>}
      </div>
      {(c.followupDate || (can && QUICK[c.status])) && (
        <div className="mb-5 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl border border-line bg-white px-4 py-3 text-sm">
          {c.followupDate && (() => { const due = c.followupDate <= new Date().toISOString().slice(0, 10); return (
            <span className={`inline-flex items-center gap-2 font-medium ${due ? "text-red-700" : "text-ink"}`}><BellRing className="size-4" />Next follow-up: {fmtDate(c.followupDate)}{due ? " · due" : ""}{c.followupNote ? <span className="font-normal text-muted"> – {c.followupNote}</span> : null}</span>); })()}
          {can && c.followupDate && <Button size="sm" variant="soft" onClick={async () => { if (await completeFollowup(c.id)) toast({ kind: "success", title: "Follow-up marked done" }); }}><Check /> Mark done</Button>}
          {can && QUICK[c.status] && (
            <span className="flex flex-wrap items-center gap-2 sm:ml-auto"><span className="text-xs text-muted">Next step:</span>
              {QUICK[c.status]!.filter((q) => nextStatuses(c.status, me.role === "president").includes(q.to)).map((q) => (
                <Button key={q.to} size="sm" variant="soft" onClick={() => { if (q.to === "completed" || q.to === "closed_finance") { setNewStatus(q.to); setSt(true); } else { updateStatus(c.id, q.to, me); toast({ kind: "success", title: "Status updated", body: statusById(q.to).label }); } }}>{q.label}</Button>))}
            </span>)}
        </div>)}
      <CaseDetailsTabs c={c} />

      <Modal open={st} onOpenChange={setSt} size="sm" title="Update case status" description={`Current: ${statusById(c.status).label}`}
        footer={<><Button variant="outline" onClick={() => setSt(false)}>Cancel</Button><Button disabled={!newStatus || newStatus === c.status} onClick={() => { updateStatus(c.id, newStatus as StatusId, me, note.trim() || undefined); toast({ kind: "success", title: "Status updated", body: statusById(newStatus as StatusId).label }); setNote(""); setSt(false); }}>Save status</Button></>}>
        <div className="grid gap-4"><Field label="New status" required><Select value={newStatus} onChange={(e) => setNewStatus(e.target.value as StatusId)}>{STATUSES.filter((x) => x.id === c.status || nextStatuses(c.status, me.role === "president").includes(x.id)).map((x) => <option key={x.id} value={x.id}>{x.label}</option>)}</Select></Field><Field label="Note (optional)"><Textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Reason or next step" /></Field></div>
      </Modal>
      <Modal open={fu} onOpenChange={setFu} size="sm" title="Follow-up" description="Log what happened and set the next follow-up. You will be reminded that day."
        footer={<><Button variant="outline" onClick={() => setFu(false)}>Cancel</Button>
          <Button disabled={fuBusy || (fuText.trim().length < 3 && fuDate === (c.followupDate ?? ""))} onClick={async () => {
            setFuBusy(true);
            if (fuText.trim().length >= 3) addTimeline(c.id, "followup", fuText.trim(), me);
            const ok = fuDate !== (c.followupDate ?? "") || fuText.trim().length >= 3 ? await setFollowup(c.id, fuDate, c.followupDate === fuDate ? c.followupNote : "") : true;
            setFuBusy(false);
            if (ok) { toast({ kind: "success", title: fuDate ? "Follow-up saved" : "Update added" }); setFuText(""); setFu(false); }
          }}>Save</Button></>}>
        <div className="grid gap-4">
          <Field label="What happened (optional)"><Textarea rows={3} value={fuText} onChange={(e) => setFuText(e.target.value)} placeholder="Spoke with sponsor; hearing set for…" /></Field>
          <Field label="Next follow-up date">
            <Input type="date" value={fuDate} min={new Date().toISOString().slice(0, 10)} onChange={(e) => setFuDate(e.target.value)} />
            <div className="mt-2 flex flex-wrap gap-2">{[[1, "Tomorrow"], [3, "3 days"], [7, "1 week"], [14, "2 weeks"]].map(([d, l]) => <Button key={String(d)} type="button" size="sm" variant="outline" onClick={() => { const x = new Date(); x.setDate(x.getDate() + (d as number)); setFuDate(x.toISOString().slice(0, 10)); }}>{l}</Button>)}
              {fuDate && <Button type="button" size="sm" variant="ghost" onClick={() => setFuDate("")}>Clear date</Button>}</div>
          </Field>
        </div>
      </Modal>
    </div>
  );
}
