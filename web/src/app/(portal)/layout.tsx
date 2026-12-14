import type { Metadata, Viewport } from "next";
import "./globals.css";
import { ToastProvider } from "@/components/ui/toast";

export const metadata: Metadata = {
  title: "IOF Seva · Case Management",
  description: "India Overseas Forum – Seva Enterprise Case Management Portal",
  icons: { icon: "/iof-logo.png", apple: "/apple-touch-icon.png" },
  appleWebApp: { capable: true, title: "IOF Seva", statusBarStyle: "black-translucent" },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1, viewportFit: "cover", themeColor: "#075b38" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="h-full">
      <body className="min-h-full">
        <ToastProvider>{children}</ToastProvider>
      </body>
    </html>
  );
}
