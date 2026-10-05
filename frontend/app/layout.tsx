import type { Metadata } from "next";
import { Fira_Sans, Fira_Code } from "next/font/google";
import "./globals.css";
import TopBar from "../components/TopBar";
import { Sidebar } from "../components/Sidebar";
import Footer from "../components/Footer";

const sans = Fira_Sans({subsets: ["latin"], weight: ["300", "400", "500", "600", "700"], variable: "--font-sans"});
const mono = Fira_Code({subsets: ["latin"], weight: ["400", "500", "600"], variable: "--font-mono"});

export const metadata: Metadata = {
  title: {default: "NEXUS DataOS", template: "%s · NEXUS DataOS"},
  description: "Governed multi-agent data intelligence platform",
  icons: {icon: "/icon.svg"},
};

export default function RootLayout({children}: {children: React.ReactNode}) {
  return (
    <html lang="en" className={`${sans.variable} ${mono.variable}`}>
      <body>
        <a className="skip-link" href="#main">Skip to content</a>
        <div className="nx-bg" aria-hidden="true">
          <div className="nx-bg-glow" />
          <div className="nx-bg-aurora" />
          <div className="nx-bg-flow">
            <svg viewBox="0 0 1440 320" preserveAspectRatio="xMidYMin slice" focusable="false">
              <path d="M-40,150 C240,110 430,200 720,150 S1180,100 1480,140" />
              <path className="acc" d="M-40,200 C260,170 460,240 760,195 S1200,150 1480,190" />
              <path className="rev" d="M-40,100 C300,60 480,140 780,100 S1220,50 1480,90" />
            </svg>
          </div>
          <div className="nx-bg-grid" />
          <div className="nx-bg-grain" />
        </div>
        <div className="nx-shell">
          <TopBar />
          <div className="nx-app">
            <Sidebar />
            <main id="main" className="nx-main">{children}</main>
          </div>
          <Footer />
        </div>
      </body>
    </html>
  );
}
