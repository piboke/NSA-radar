const $=id=>document.getElementById(id);
const fmt=n=>n.toLocaleString("pl-PL");
const esc=s=>String(s??"").replace(/[&<>"']/g,x=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[x]));
const key=s=>String(s||"").normalize("NFKC").toUpperCase().replace(/\s/gu,"");
const fold=s=>String(s??"").normalize("NFKD").toLowerCase().replace(/ł/g,"l").replace(/\p{M}/gu,"").trim();
function bucket(s){let h=2166136261;for(const b of new TextEncoder().encode(key(s)))h=Math.imul(h^b,16777619)>>>0;return(h&255).toString(16).padStart(2,"0");}
const source="https://orzeczenia.nsa.gov.pl/cbo/do/query";
const scopeRoot="data/full-index/";
let manifest=null, controller=null, activeRun=0, entries=[], total=0, page=1, inspected=0, allDone=false;
const limit=1000,pageSize=20;
const values = (el,o)=>{el.innerHTML=o.map(([value,label])=>'<option value="'+esc(value)+'">'+esc(label)+'</option>').join("")};
function updateMode(){const exact=$("mode").value==="signature";for(const id of ["year-label","month-label"])$(id).hidden=exact;$("query-label").firstChild.textContent=exact?"Pełna sygnatura":"Szukane słowa (metadane)";$("query").placeholder=exact?"np. II SAB/Łd 62/26":"np. informacji publicznej";}
function years(){return [...new Set(Object.keys(manifest.months).map(x=>x.slice(0,4)))].sort((a,b)=>b.localeCompare(a))}
function updateMonths(){const y=$("year").value;values($("month"),[["","Wszystkie miesiące roku"],...Object.keys(manifest.months).filter(m=>m.startsWith(y+"-")).sort((a,b)=>b.localeCompare(a)).map(m=>[m,m])]);}
function readFilters(){return {exact:$("mode").value==="signature",query:$("query").value.trim(),year:$("year").value,month:$("month").value,court:$("court").value,result:fold($("result").value),organ:fold($("organ").value),from:$("from").value,to:$("to").value};}
function match(row,f){
 const [id,caseId,sig,date,court,kind,result,subject,organ,filing,symbols,keywords]=row;
 if(f.court&&court!==f.court||f.from&&(!date||date<f.from)||f.to&&(!date||date>f.to)||f.result&&!fold(kind+" "+result).includes(f.result)||f.organ&&!fold(organ).includes(f.organ))return false;
 if(f.exact)return key(sig)===key(f.query);
 const hay=fold([sig,subject,keywords,symbols,result,organ,kind].join(" "));
 return fold(f.query).split(/\s+/).every(word=>hay.includes(word));
}
async function loadShard(meta,signal){
 const r=await fetch(scopeRoot+meta.path+"?v=20261223",{signal});if(!r.ok)throw Error("Nie udało się pobrać fragmentu indeksu ("+r.status+").");
 const buf=await r.arrayBuffer();
 let decoded;
 const bytes=new Uint8Array(buf);
 if(bytes[0]===31&&bytes[1]===139){
  if(typeof DecompressionStream==="undefined")throw Error("Ta przeglądarka nie obsługuje rozpakowywania indeksu. Użyj nowszej przeglądarki lub oficjalnej CBOSA.");
  // SHA verification only on compressed bytes (some servers transparently decode).
  if(crypto.subtle){const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",buf)),x=>x.toString(16).padStart(2,"0")).join("");if(hash!==meta.sha256)throw Error("Błąd sumy kontrolnej fragmentu indeksu.");}
  decoded=await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
 }else decoded=new TextDecoder().decode(buf);
 const a=JSON.parse(decoded);if(!Array.isArray(a)||a.length!==meta.rows||a.some(r=>!Array.isArray(r)||r.length!==manifest.fields.length))throw Error("Fragment indeksu jest niekompletny.");
 return a;
}
function metric(label,n,note){return '<div class="metric"><div class="label">'+esc(label)+'</div><div class="number">'+esc(fmt(n))+'</div><div class="note">'+esc(note)+'</div></div>';}
function card(r){const [id,caseId,sig,date,court,kind,result,subject,organ,filing,symbols,keywords]=r;const fields=[["Rodzaj organu",organ],["Przedmiot sprawy",subject],["Data wpływu sprawy",filing],["Symbole sprawy",symbols],["Hasła tematyczne",keywords]];return '<article class="case-card"><div><div class="meta"><span class="tag">'+esc(kind||"Rodzaj nieustalony")+'</span><span>'+esc(date||"Data nieustalona")+'</span></div><h4>'+esc(sig||"Brak sygnatury w archiwum")+'</h4><div class="muted small">'+esc(court||"Sąd nieustalony")+'</div><p class="result">'+esc(result||"Brak opisu wyniku")+'</p><div class="field-grid">'+fields.map(([k,v])=>'<div><strong>'+esc(k)+'</strong>'+esc(v||"Brak danych")+'</div>').join("")+'</div><p class="muted small index-id">ID w archiwum: '+esc(id)+' · źródło: NSA / CBOSA, 23.12.2026</p></div><div class="case-controls">'+(sig?'<button class="secondary copy-sig" data-sig="'+esc(sig)+'">Kopiuj sygnaturę</button>':'')+'<a href="'+source+'" target="_blank" rel="noopener">Odszukaj w CBOSA ↗</a></div></article>';}
function render(){const shown=entries.length,max=Math.max(1,Math.ceil(shown/pageSize));page=Math.max(1,Math.min(max,page));$("summary").hidden=false;$("summary").innerHTML=metric("Dopasowane orzeczenia",total,"W całym wybranym zakresie")+metric("Sprawdzone orzeczenia",inspected,"W pobranych fragmentach")+metric("Dostępne na liście",shown,total>limit?"Pierwsze 1 000; zawęź filtry":"Wszystkie dopasowania");$("page-info").textContent=fmt(total)+" dopasowań"+(total>limit?" · pokazano "+fmt(shown)+" najnowszych":"");$("results").innerHTML=shown?entries.slice((page-1)*pageSize,page*pageSize).map(card).join(""):'<p class="empty">Brak dopasowań w wybranym zakresie zrzutu. Nie oznacza braku dokumentu w aktualnej bazie NSA.</p>';$("pagination").hidden=shown<=pageSize;$("pages").textContent=page+" / "+max;$("prev").disabled=page===1;$("next").disabled=page===max;document.querySelectorAll(".copy-sig").forEach(b=>b.onclick=async()=>{try{await navigator.clipboard.writeText(b.dataset.sig);b.textContent="Skopiowano";}catch{b.textContent=b.dataset.sig;}});}
async function search(e){e?.preventDefault();if(!manifest)return;const f=readFilters();if(f.exact&&!f.query){$("status").textContent="Wpisz pełną sygnaturę.";return;}if(f.from&&f.to&&f.from>f.to){$("status").textContent="Data od nie może być późniejsza niż data do.";return;}if(controller)controller.abort();controller=new AbortController();const signal=controller.signal,run=++activeRun;entries=[];total=0;page=1;inspected=0;allDone=false;$("summary").hidden=true;$("page-info").textContent="";$("pagination").hidden=true;$("results").innerHTML='<p class="empty">Przeszukuję wybrany zakres…</p>';$("search").disabled=true;$("stop").hidden=false;
 const shards=f.exact?[manifest.signatures[bucket(f.query)]].filter(Boolean):Object.entries(manifest.months).filter(([m])=>(f.month?m===f.month:m.startsWith(f.year+"-"))&&(!f.from||m>=f.from.slice(0,7))&&(!f.to||m<=f.to.slice(0,7))).sort((a,b)=>b[0].localeCompare(a[0])).map(([,s])=>s);
 try{for(let i=0;i<shards.length;i++){if(signal.aborted)throw new DOMException("Aborted","AbortError");$("status").textContent="Przeszukuję "+(i+1)+" z "+shards.length+" fragmentów…";const rows=await loadShard(shards[i],signal);if(run!==activeRun)return;if(signal.aborted)throw new DOMException("Aborted","AbortError");inspected+=rows.length;for(const row of rows)if(match(row,f)){total++;if(entries.length<limit)entries.push(row);}}
 if(run!==activeRun)return;allDone=true;$("status").textContent="Zakończono wyszukiwanie." ;render();
 }catch(err){if(run!==activeRun)return;entries=[];total=0;inspected=0;$("results").innerHTML='<p class="empty">'+esc(err.name==="AbortError"?"Wyszukiwanie przerwane. Wyniki częściowe nie zostały pokazane.":err.message+" Wyniki częściowe nie zostały pokazane.")+'</p>';$("status").textContent="Wyszukiwanie nieukończone.";}
 finally{if(run===activeRun){$("search").disabled=false;$("stop").hidden=true;controller=null;}}}
async function init(){try{const r=await fetch(scopeRoot+"manifest.json?v=20261223");if(!r.ok)throw Error("Indeks niedostępny.");manifest=await r.json();if(manifest.coverage!=="full_archive"||Object.values(manifest.months).reduce((a,s)=>a+s.rows,0)!==manifest.rulings||Object.values(manifest.signatures).reduce((a,s)=>a+s.rows,0)!==manifest.signatureIndexed)throw Error("Nieprawidłowy manifest indeksu.");
 $("coverage").textContent=fmt(manifest.rulings)+" orzeczeń, "+fmt(manifest.cases)+" spraw. Stan archiwum: 23 grudnia 2026 r.";
 $("quality").textContent="Każde orzeczenie powiązano z rekordem sprawy. "+fmt(manifest.signatureIndexed)+" orzeczeń można wyszukać po pełnej sygnaturze; "+fmt(manifest.missing.signature||0)+" nie ma sygnatury w eksporcie, lecz pozostają dostępne według daty i metadanych. Bez poprawnej daty wpływu sprawy: "+fmt(manifest.missing.filingDate||0)+" orzeczeń. Brak haseł tematycznych w metadanych: "+fmt(manifest.missing.keywords||0)+" orzeczeń. Wyszukiwanie słów sprawdza dosłowne fragmenty metadanych (bez uwzględniania odmiany wyrazów), a nie sentencję i uzasadnienie. Link prowadzi do oficjalnego formularza CBOSA, gdzie wkleisz sygnaturę; archiwum aktualizujemy niezależnie od aktualnej wyszukiwarki NSA.";
 values($("year"),years().map(y=>[y,y]));updateMonths();values($("court"),[["","Wszystkie sądy"],...Object.keys(manifest.courts).sort((a,b)=>a.localeCompare(b,"pl")).map(x=>[x,x])]);$("search").disabled=false;$("status").textContent="Indeks gotowy.";
 }catch(err){$("coverage").textContent=err.message;$("status").textContent="Nie można rozpocząć wyszukiwania.";} }
$("search-form").addEventListener("submit",search);$("mode").onchange=updateMode;$("year").onchange=updateMonths;$("stop").onclick=()=>controller?.abort();$("reset").onclick=()=>{controller?.abort();activeRun++;controller=null;$("search-form").reset();updateMonths();updateMode();entries=[];total=0;inspected=0;$("summary").hidden=true;$("pagination").hidden=true;$("stop").hidden=true;$("search").disabled=!manifest;$("page-info").textContent="";$("results").innerHTML='<p class="empty">Ustaw filtry i kliknij Szukaj.</p>';$("status").textContent="Filtry wyczyszczone.";};$("prev").onclick=()=>{page--;render();$("results").scrollIntoView();};$("next").onclick=()=>{page++;render();$("results").scrollIntoView();};init();
