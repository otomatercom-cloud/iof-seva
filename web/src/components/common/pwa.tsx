"use client";
import { useEffect, useState } from "react";
import { Download, X } from "lucide-react";
import { Button } from "@/components/ui/button";

type BIP = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> };
const KEY = "iof_install_dismissed";

export function PwaSetup() {
  const [evt, setEvt] = useState<BIP | null>(null);
  const [ios, setIos] = useState(false);
  const [hidden, setHidden] = useState(true);
  /* eslint-disable react-hooks/set-state-in-effect -- browser-only install state, read once on mount */
  useEffect(() => {
    if ("serviceWorker" in navigator && process.env.NODE_ENV === "production") navigator.serviceWorker.register("/sw.js").catch(() => null);
    const standalone = window.matchMedia("(display-mode: standalone)").matches || (navigator as unknown as { standalone?: boolean }).standalone;
    let dismissed = false;
    try { dismissed = localStorage.getItem(KEY) === "1"; } catch { /* private mode */ }
    if (standalone || dismissed) return;
    const isIos = /iphone|ipad|ipod/i.test(navigator.userAgent) && !/crios|fxios/i.test(navigator.userAgent);
    if (isIos) { setIos(true); setHidden(false); }
    const on = (e: Event) => { e.preventDefault(); setEvt(e as BIP); setHidden(false); };
    window.addEventListener("beforeinstallprompt", on);
    return () => window.removeEventListener("beforeinstallprompt", on);
  }, []);
  if (hidden) return null;
  const close = () => { setHidden(true); try { localStorage.setItem(KEY, "1"); } catch { /* ignore */ } };
  return (
    <div role="region" aria-label="Install app" className="fixed inset-x-3 bottom-3 z-50 flex items-center gap-3 rounded-2xl bg-brand-dark p-3 pl-4 text-sm text-white shadow-2xl lg:hidden" style={{ marginBottom: "env(safe-area-inset-bottom)" }}>
      <Download className="size-5 shrink-0 text-saffron" aria-hidden />
      <p className="min-w-0 flex-1">{ios ? "Install IOF Seva: tap Share, then “Add to Home Screen”." : "Install IOF Seva on your phone for quick access."}</p>
      {evt && <Button size="sm" variant="saffron" onClick={async () => { await evt.prompt(); await evt.userChoice.catch(() => null); close(); }}>Install</Button>}
      <button onClick={close} aria-label="Dismiss" className="rounded-md p-1.5 hover:bg-white/10"><X className="size-4" /></button>
    </div>
  );
}
