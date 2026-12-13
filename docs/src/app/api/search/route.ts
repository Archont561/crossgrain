import { createFromSource } from 'fumadocs-core/search/server';
import { source } from '@/lib/source';

// Static export: pre-render the search index during `next build`.
export const revalidate = false;
export const { staticGET: GET } = createFromSource(source);
