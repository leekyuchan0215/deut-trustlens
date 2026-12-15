import type { Metadata } from "next";

import "./globals.css";
import { ToastProvider } from "@/components/common/Toast";

export const metadata: Metadata = {
  title: "TrustLens — AI Answer Verification",
  description: "GPT, Claude, Gemini의 답변을 비교하고 검증하는 TrustLens",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="ko"
      className="h-full antialiased"
    >
      <body className="min-h-full flex flex-col text-slate-900">
        <ToastProvider>{children}</ToastProvider>
      </body>
    </html>
  );
}
