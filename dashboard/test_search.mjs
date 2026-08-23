#!/usr/bin/env node
import assert from 'node:assert/strict'
import {
  searchBearerAuthorized,
  searchBearerMatches,
  searchSnapshot,
} from './server.mjs'


const snapshot = {
  vms: [
    {
      vm: 'sp-w2', lane: 'fundraise', state: 'working',
      summary: 'Acme investor outreach advances', needs: '',
      keywords: ['acme', 'Café launch'], task: 'prepare the investor deck',
      lastInstruction: 'Contact Dana Lee',
    },
    {
      vm: 'acme-w7', lane: 'infra', state: 'done',
      summary: 'Acme cache service rollout completes', needs: '',
      keywords: ['cache service'], task: 'deploy the cache',
      lastInstruction: 'Verify production latency',
    },
    {
      vm: 'ml-w3', lane: 'research', state: 'waiting_for_human',
      summary: 'Café benchmark analysis awaits review', needs: 'approve sample size',
      keywords: ['benchmarks'], task: 'compare speech models',
      lastInstruction: 'Review Acme methodology',
    },
  ],
}


function testAliasMatching() {
  assert.deepEqual(searchSnapshot(snapshot, 'sp2').results.map(row => row.host), ['sp-w2'])
  assert.deepEqual(searchSnapshot(snapshot, 'w2').results.map(row => row.host), ['sp-w2'])
  assert.deepEqual(searchSnapshot(snapshot, '2').results.map(row => row.host), ['sp-w2'])
}


function testKeywordScoringOrder() {
  const results = searchSnapshot(snapshot, 'acme').results
  assert.deepEqual(results.map(row => row.host), ['sp-w2', 'acme-w7', 'ml-w3'])
  assert.ok(results[0].score > results[1].score)
  assert.ok(results[1].score > results[2].score)
  assert.deepEqual(results[0].matched, ['summary', 'keywords'])
}


function testAndSemantics() {
  const results = searchSnapshot(snapshot, 'acme fund').results
  assert.deepEqual(results.map(row => row.host), ['sp-w2'])
  assert.deepEqual(results[0].matched, ['lane', 'summary', 'keywords'])
}


function testEmptyQuery() {
  const results = searchSnapshot(snapshot, '').results
  assert.deepEqual(results.map(row => row.host), ['acme-w7', 'ml-w3', 'sp-w2'])
  assert.ok(results.every(row => row.score === 0 && row.matched.length === 0))
}


function testFoldedCaseMatching() {
  const results = searchSnapshot(snapshot, 'CAFÉ').results
  assert.deepEqual(results.map(row => row.host), ['sp-w2', 'ml-w3'])
  assert.ok(results[0].score > results[1].score)
}


function testSearchBearerAuthentication() {
  const password = 'dashboard-secret'
  assert.equal(searchBearerMatches('Bearer dashboard-secret', password), true)
  assert.equal(searchBearerMatches('Bearer wrong-secret', password), false)
  assert.equal(searchBearerMatches('Basic dashboard-secret', password), false)
  assert.equal(searchBearerMatches('Bearer dashboard-secret ', password), false)
  assert.equal(searchBearerAuthorized(
    'GET', '/api/search', 'Bearer dashboard-secret', password), true)
  assert.equal(searchBearerAuthorized(
    'POST', '/api/search', 'Bearer dashboard-secret', password), false)
  assert.equal(searchBearerAuthorized(
    'GET', '/api/fleet', 'Bearer dashboard-secret', password), false)
}


function main() {
  testAliasMatching()
  testKeywordScoringOrder()
  testAndSemantics()
  testEmptyQuery()
  testFoldedCaseMatching()
  testSearchBearerAuthentication()
  console.log('test_search: PASS')
}


main()
