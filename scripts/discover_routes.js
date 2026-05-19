#!/usr/bin/env node
/**
 * Crawl a product (after login) to discover all reachable routes — used to bootstrap a
 * <product>-memory.md URL map.
 *
 * Strategy:
 *   1. Login (reuses scripts/record_pages.js auth logic)
 *   2. From the landing page, find all <a href> links to same-origin pages
 *   3. BFS up to --max-depth, --max-pages
 *   4. For each visited page: capture URL, title, primary h1, and any data-test selectors
 *   5. Emit work/routes.json
 *
 * Usage:
 *   node scripts/discover_routes.js <auth.json> [--max-depth 3] [--max-pages 50]
 *
 * PHASE: P1 (basic), P3 (advanced: detect modal flows, identify danger buttons)
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const auth_json = process.argv[2];
if (!auth_json) { console.error('usage: discover_routes.js <auth.json> [--max-depth N] [--max-pages N]'); process.exit(1); }

// TODO(P1): implement BFS crawl
console.error('TODO(P1): discover_routes.js — implement BFS crawler');
process.exit(2);
