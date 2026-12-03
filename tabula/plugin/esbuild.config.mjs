import esbuild from 'esbuild';
import { execSync } from 'node:child_process';
execSync('node scripts/build-charte.mjs', { stdio: 'inherit' });
const test = process.argv.includes('--banc');
await esbuild.build({
  entryPoints: [test ? 'test/banc/banc.ts' : 'src/main.ts'],
  bundle: true, format: test ? 'iife' : 'cjs', target: 'es2020', logLevel: 'info', sourcemap: false, treeShaking: true,
  outfile: test ? 'test/banc/banc.js' : 'dist/main.js',
  external: test ? [] : ['obsidian', 'electron', '@codemirror/*', '@lezer/*'],
  alias: test ? { obsidian: './test/banc/obsidian-mock.ts', '@codemirror/state': './node_modules/@codemirror/state' } : {},
});
