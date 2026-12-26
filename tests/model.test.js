import test from "node:test";import assert from "node:assert/strict";import fs from "node:fs";
import {normalizeDataset,filterCases,filterOrgans,sums,rate,median,days,resultGroup,csv,contains,level} from "../docs/model.js";
const cases=normalizeDataset(JSON.parse(fs.readFileSync(new URL("../docs/data/cases.json",import.meta.url))));
const stats=JSON.parse(fs.readFileSync(new URL("../docs/data/stats.json",import.meta.url)));
test("all 16 court data rows and denominators reconcile",()=>{assert.equal(stats.courts.length,16);assert.equal(stats.courts.reduce((a,x)=>a+x.acts,0),59440);assert.equal(stats.courts.reduce((a,x)=>a+x.inactivity,0),13793)});
test("all institution groups reconcile with report",()=>{for(const [group,count,incoming,judgments,upheld] of [["Organy centralne",91,17404,13463,3728],["Izby Administracji Skarbowej",16,8941,7171,1819],["SKO",49,15515,12160,3920]]){const g=stats.organs.filter(x=>x.group===group);assert.equal(g.length,count);assert.deepEqual(sums(g),{incoming,judgments,upheld});for(const x of g)assert.ok(x.upheld<=x.judgments)}});
test("organ query, minimum, and correct denominator",()=>{let a=filterOrgans(stats.organs,{group:"Organy centralne",query:"Krajowej informacji skarbowej",min:30});assert.equal(a.length,1);assert.equal(a[0].judgments,1269);assert.equal(a[0].upheld,733);assert.equal(rate(3,0),null);assert.ok(Math.abs(rate(a[0].upheld,a[0].judgments)-57.762)<0.01)});
test("sample search with accents and joined filters",()=>{assert.equal(cases.records.length,36);assert.ok(contains("Łódź","lodz"));let a=filterCases(cases.records,{query:"zgierz",topic:"Informacja publiczna",level:"WSA"});assert.equal(a.length,1);assert.equal(a[0].signature,"II SAB/Łd 62/26");assert.equal(days(a[0]),84);assert.equal(median([null,1,7,5,3]),4);assert.equal(median([null]),null)});
test("NSA appeal outcomes stay separate",()=>{let x=cases.records.find(c=>c.id==="35E8DB945D");assert.equal(level(x),"NSA");assert.match(resultGroup(x),/^NSA:/);assert.match(resultGroup(cases.records.find(c=>c.id==="C1F3EC2495")),/częściowy/)});
test("import rejects duplicate, dates, source injection and retains unknowns",()=>{let r=cases.records[0];assert.throws(()=>normalizeDataset({records:[r,r]}));assert.throws(()=>normalizeDataset({records:[{...r,source:"javascript:alert(1)"}]}));assert.throws(()=>normalizeDataset({records:[{...r,judgmentDate:"2026-02-31"}]}));assert.equal(normalizeDataset({records:[{...r,finality:"??",filingDate:null}]}).records[0].finality,"nieustalona")});
test("CSV escaping and formula protection",()=>{assert.match(csv([['=SUM(A1)','a"b']],["x","y"]),/"'=SUM\(A1\)";"a""b"/)});

test("month filter uses judgment year and month, combines with year",()=>{
 const r=[{judgmentDate:"2025-11-02"},{judgmentDate:"2026-11-07"},{judgmentDate:"2026-12-01"}];
 assert.equal(filterCases(r,{month:"2026-11"}).length,1);
 assert.equal(filterCases(r,{month:"2026-11",year:"2025"}).length,0);
 assert.equal(filterCases(r,{year:"2026"}).length,2);
});
