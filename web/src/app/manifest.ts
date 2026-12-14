import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "IOF Seva", short_name: "IOF Seva", description: "India Overseas Forum – case management",
    start_url: "/dashboard", scope: "/", display: "standalone", orientation: "portrait",
    background_color: "#075b38", theme_color: "#0b2545",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
    shortcuts: [{ name: "My cases", url: "/cases" }, { name: "New case", url: "/cases/new" }],
  };
}
