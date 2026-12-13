import "./globals.css";
import Shell from "@/components/Shell";
import { THEME_BOOT_SCRIPT, ThemeProvider } from "@/lib/theme";
import { AuthProvider } from "@/lib/auth";
import { LiveProvider } from "@/lib/useLive";

export const metadata = { title: "SafeSight · Care monitoring" };
export const viewport = { width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: THEME_BOOT_SCRIPT }} /></head>
      <body>
        <ThemeProvider><AuthProvider><LiveProvider><Shell>{children}</Shell></LiveProvider></AuthProvider></ThemeProvider>
      </body>
    </html>
  );
}
