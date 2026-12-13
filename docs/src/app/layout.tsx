import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import { RootProvider } from 'fumadocs-ui/provider/next';
import './global.css';

export const metadata: Metadata = {
  title: { default: 'Crossgrain — the workspace task runner', template: '%s · Crossgrain' },
  description: 'A small, workspace-aware task runner for projects that work together.',
  icons: { icon: '/crossgrain-mark.svg' },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="en" suppressHydrationWarning><body className="flex min-h-screen flex-col"><RootProvider search={{ options: { type: 'static' } }}>{children}</RootProvider></body></html>;
}
