import { expect, test } from 'bun:test';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);

test('Wind4 CLI generates utilities from source without an extra reset', () => {
  const temp = mkdtempSync(path.join(tmpdir(), 'crossgrain-uno-test-'));
  try {
    const source = path.join(temp, 'example.tsx');
    const output = path.join(temp, 'uno.css');
    writeFileSync(source, '<div className="flex w-23 hover:bg-red-500">Example</div>');
    execFileSync(process.execPath, [
      'node_modules/@unocss/cli/bin/unocss.mjs', source,
      '--preflights', '--out-file', output,
    ], { cwd: process.cwd(), stdio: 'pipe' });
    const css = readFileSync(output, 'utf8');
    expect(css).toMatch(/\.flex\s*\{/);
    expect(css).toMatch(/\.w-23\s*\{/);
    expect(css).toMatch(/hover\\:bg-red-500/);
    expect(css).not.toMatch(/box-sizing:\s*border-box/);
  } finally {
    rmSync(temp, { recursive: true, force: true });
  }
});

test('Fumadocs prebuilt stylesheet is available for its components', () => {
  const css = readFileSync(require.resolve('fumadocs-ui/style.css'), 'utf8');
  expect(css).toMatch(/#nd-docs-layout/);
  expect(css).toMatch(/--color-fd-/);
});
