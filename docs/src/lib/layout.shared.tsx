import Image from 'next/image';
import type { BaseLayoutProps } from 'fumadocs-ui/layouts/shared';

export function baseOptions(): BaseLayoutProps {
  return {
    nav: { title: <span className="docs-brand"><Image src="/crossgrain-mark.svg" alt="" aria-hidden="true" width={32} height={32} /> <span>crossgrain</span><span className="brand-muted">/ docs</span></span>, url: '/' },
  };
}
