import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const a=JSON.parse(readFileSync(new URL('../docs/data/archive.json',import.meta.url)));
const sum=rows=>rows.reduce((s,[,n])=>s+n,0);
test('full archive counts reconcile with separate units and dated distributions',()=>{
 assert.equal(a.coverage,'full_archive');
 assert.equal(a.rulings,a.joined_rulings);
 assert.equal(a.rulings,a.processing.ruling_records);
 assert.equal(a.cases,a.processing.case_records);
 assert.equal(sum(a.rulings_by_year),a.rulings);
 assert.equal(sum(a.rulings_by_month),a.rulings);
 assert.equal(sum(a.courts),a.rulings);
 assert.ok(sum(a.case_filings_by_year)<=a.cases);
 assert.ok(a.cases-sum(a.case_filings_by_year)<=a.processing.incomplete_case);
 assert.ok(sum(a.types)<=a.rulings);
 for (const [year,n] of a.rulings_by_year) assert.equal(sum(a.rulings_by_month.filter(([month])=>month.startsWith(year+'-'))),n);
});
