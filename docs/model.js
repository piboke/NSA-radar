export const fmt=n=>n===null||n===undefined||!Number.isFinite(n)?"—":new Intl.NumberFormat("pl-PL",{maximumFractionDigits:2}).format(n);
export const pc=n=>n===null?"—":fmt(n)+"%";
export const fold=s=>String(s??"").toLocaleLowerCase("pl").normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/ł/g,"l");
export const contains=(s,q)=>fold(q).trim().split(/\s+/).every(t=>fold(s).includes(t));
export const rate=(a,b)=>b>0?100*a/b:null;
export const days=c=>{if(!c.filingDate||!c.judgmentDate)return null;const t=(Date.parse(c.judgmentDate)-Date.parse(c.filingDate))/86400000;return Number.isFinite(t)&&t>=0?Math.round(t):null};
export const median=xs=>{let a=xs.filter(x=>x!==null&&Number.isFinite(x)).sort((a,b)=>a-b);return a.length?(a[(a.length-1)>>1]+a[a.length>>1])/2:null};
export const level=c=>fold(c.court).includes("naczelny sad administracyjny")||/^NSA$/i.test(c.court)?"NSA":fold(c.court).includes("wojewodzki sad administracyjny")||/^WSA\b/i.test(c.court)?"WSA":"Inne";
export function resultGroup(c){
 const r=fold(c.result);
 if(level(c)==="NSA"){
   if(r.includes("uchylono")&&r.includes("oddalono skarge")&&!r.includes("kasacyjna"))return "NSA: uchylenie wyroku i oddalenie skargi";
   if(r.includes("uchylono")||r.includes("uwzgledniono skarge kasacyjna"))return "NSA: uchylenie / uwzględnienie";
   if(r.includes("oddalono skarge kasacyjna"))return "NSA: oddalenie kasacji";
   return "NSA: inny wynik";
 }
 if((r.includes("uchylono")||r.includes("zobowiazano")||r.includes("stwierdzono")||r.includes("uwzgledniono"))&&r.includes("oddalono"))return "WSA: wynik częściowy";
 if(r.includes("stwierdzono")&&r.includes("bezczynnosc"))return "WSA: stwierdzenie bezczynności";
 if(r.includes("zobowiazano"))return "WSA: zobowiązanie organu";
 if(r.includes("uchylono")||r.includes("stwierdzono niewaznosc")||r.includes("uwzgledniono"))return "WSA: uchylenie / uwzględnienie";
 if(r.includes("oddalono"))return "WSA: oddalenie";
 if(r.includes("odrzucono")||r.includes("umorzono"))return "WSA: odrzucenie / umorzenie";
 return "Inny / nieklasyfikowany";
}
export const caseText=c=>[c.signature,c.kind,c.court,c.organ,c.organDetail,c.topic,c.topicRaw,c.symbols,c.result,c.procedure,c.summary,...(c.legal??[])].filter(Boolean).join(" ");
export function filterCases(records,f={}){
 return records.filter(c=>(!f.query||contains(caseText(c),f.query))&&(!f.topic||c.topic===f.topic)&&(!f.level||level(c)===f.level)&&(!f.court||c.court===f.court)&&(!f.year||c.judgmentDate.slice(0,4)===String(f.year))&&(!f.month||c.judgmentDate.slice(0,7)===String(f.month))&&(!f.organ||c.organ===f.organ)&&(!f.result||resultGroup(c)===f.result)&&(!f.finality||c.finality===f.finality)&&(!f.procedure||c.procedure===f.procedure));
}
export function sortCases(records,by="date"){return [...records].sort((a,b)=>by==="duration"?(days(b)??-1)-(days(a)??-1)||b.judgmentDate.localeCompare(a.judgmentDate):by==="oldest"?a.judgmentDate.localeCompare(b.judgmentDate):b.judgmentDate.localeCompare(a.judgmentDate));}
export function filterOrgans(records,f={}){
 return records.filter(x=>(!f.group||x.group===f.group)&&x.judgments>=Number(f.min??0)&&(!f.query||contains(x.name,f.query))).sort((a,b)=>{
 const by=f.sort??"judgments";if(by==="name")return a.name.localeCompare(b.name,"pl");
 if(by==="rate")return (rate(b.upheld,b.judgments)??-1)-(rate(a.upheld,a.judgments)??-1)||b.judgments-a.judgments;
 return b[by]-a[by]||a.name.localeCompare(b.name,"pl");
 });
}
export const groupCount=(xs,fn)=>[...xs.reduce((m,x)=>{const k=fn(x);m.set(k,(m.get(k)??0)+1);return m},new Map()).entries()].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0],"pl"));
export const sums=xs=>xs.reduce((a,x)=>({incoming:a.incoming+x.incoming,judgments:a.judgments+x.judgments,upheld:a.upheld+x.upheld}),{incoming:0,judgments:0,upheld:0});
export const safeSource=url=>{try{let u=new URL(url);return u.protocol==="https:"&&u.hostname==="orzeczenia.nsa.gov.pl"&&/^\/doc\/[A-Za-z0-9._-]+$/.test(u.pathname)?u.href:null}catch{return null}};
function validDate(s){if(typeof s!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(s)||!Number.isFinite(Date.parse(s)))return false;return new Date(s).toISOString().slice(0,10)===s;}
export function normalizeDataset(v){
 if(!v||!Array.isArray(v.records)||!v.records.length)throw Error("Oczekiwano obiektu z niepustą tablicą records.");
 const required=["id","signature","court","judgmentDate","organ","result","source","retrieved"];
 const seen=new Set(),records=[];
 for(const [i,r] of v.records.entries()){
   if(!r||typeof r!=="object")throw Error("Niepoprawny rekord "+(i+1));
   for(const k of required)if(typeof r[k]!=="string"||!r[k].trim())throw Error("Brak pola "+k+" w rekordzie "+(i+1));
   if(!validDate(r.judgmentDate)||!validDate(r.retrieved)||(r.filingDate&&!validDate(r.filingDate)))throw Error("Niepoprawna data w rekordzie "+(i+1));
   if(r.filingDate&&r.filingDate>r.judgmentDate)throw Error("Data wpływu późniejsza niż orzeczenie w rekordzie "+(i+1));
   if(!safeSource(r.source))throw Error("Niedozwolony link źródłowy w rekordzie "+(i+1));
   if(seen.has(r.id))throw Error("Powtórzony identyfikator "+r.id);seen.add(r.id);
   const str=(k,by="")=>typeof r[k]==="string"?r[k].slice(0,k==="summary"?20000:6000):by;
   records.push({id:str("id"),signature:str("signature"),court:str("court"),judgmentDate:r.judgmentDate,filingDate:r.filingDate||null,organ:str("organ"),result:str("result"),source:safeSource(r.source),retrieved:r.retrieved,kind:str("kind","Orzeczenie"),topic:str("topic","Inne"),symbols:str("symbols"),topicRaw:str("topicRaw"),procedure:str("procedure","Nieustalony"),finality:["prawomocne","nieprawomocne"].includes(r.finality)?r.finality:"nieustalona",organDetail:str("organDetail"),summary:str("summary"),legal:Array.isArray(r.legal)?r.legal.filter(x=>typeof x==="string").slice(0,50):[],dataQuality:str("dataQuality","Import lokalny")});
 }
 return {meta:{title:typeof v.meta?.title==="string"?v.meta.title:"Import lokalny",description:typeof v.meta?.description==="string"?v.meta.description:"Zakres importu nieustalony",retrieved:typeof v.meta?.retrieved==="string"?v.meta.retrieved:"nieustalona",coverage:typeof v.meta?.coverage==="string"?v.meta.coverage:"unknown"},records};
}
export function csv(rows,headers){const val=x=>{let s=String(x??"");if(/^\s*[=+\-@\t\r]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"'};return "\uFEFF"+[headers.map(val).join(";"),...rows.map(r=>r.map(val).join(";"))].join("\r\n")}
