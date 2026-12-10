#!/usr/bin/env node
/**
 * A fresh install shows the superadmin setup, not the login.
 *
 * The desktop window opens while the app is still starting its backends. Until
 * the orchestrator is up, the front door answers `/api/admin/state` with 502.
 * The layout used to "fail open" on any error and show the login, which asks
 * for a masterkey that a fresh install does not have yet. The owner hit exactly
 * this with Clodia Personal 0.30.1.
 *
 * The layout must retry the check while the backend starts, and fall open only
 * when the endpoint is missing (404).
 *
 * LIMIT: this checks the text of the file, not the rendered DOM.
 */
import { readFileSync } from 'node:fs';

const src = readFileSync(new URL('../src/routes/+layout.svelte', import.meta.url), 'utf8');
const fail = (m) => { console.error(`setup waits for backend: ${m}`); process.exit(1); };

const fn = src.match(/async function checkInitialized\(\)[\s\S]*?\n\t}\n/);
if (!fn) fail('checkInitialized() is missing from +layout.svelte');
const body = fn[0];
if (!/for \(;;\)|while \(/.test(body)) fail('checkInitialized() does not retry');
if (!/status === 404\) return true/.test(body)) fail('only a 404 may fall open');
if (/catch\s*\{\s*\/\/[^\n]*\n\s*instanceInitialized = true/.test(src)) fail('the old fail-open on any error is back');
if (!/instanceInitialized = await checkInitialized\(\)/.test(src)) fail('onMount does not use checkInitialized()');
console.log('setup gate: waits for the backend, falls open only on 404 ✓');
