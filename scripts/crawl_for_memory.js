#!/usr/bin/env node
/**
 * Bootstrap a <product>-memory.md file from a live product.
 *
 * Wraps discover_routes.js to also capture:
 *   - Per-route screenshots (so the agent can build content descriptions)
 *   - Danger-button detection (text matching: "Delete", "Run", "Trigger", "Reset", "Purge",
 *     etc.; class hints: "btn-danger", "destructive")
 *   - Auth flow notes (single-step vs two-step login)
 *
 * Emits a draft <product>-memory.md to stdout — user reviews and saves to
 * ~/.claude/projects/<slug>/memory/.
 *
 * Usage:
 *   node scripts/crawl_for_memory.js <auth.json> --product-name <slug>
 *
 * PHASE: P3
 */
console.error('TODO(P3): crawl_for_memory.js — implement memory-file bootstrap');
process.exit(2);
