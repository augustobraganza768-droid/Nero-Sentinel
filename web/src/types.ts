export type Status='up'|'down'|'degraded'|'unknown';
export type Sample={at:string;ok:boolean;latency_ms:number|null;status_code:number|null;reason:string};
export type Bucket={at:string;count:number;availability:number|null;latency_ms:number|null};
export type Monitor={id:string;name:string;kind:string;url:string|null;status:Status;last_check:Sample|null;samples:number;successes:number;latency_samples:number;latency_total_ms:number;availability:number|null;latency_ms:number|null;series:Bucket[];recent:Sample[]};
export type Incident={id:number;monitor_id:string;monitor_name:string;opened_at:string;resolved_at:string|null;reason:string};
export type Overview={mode:'demo'|'live';as_of:string;hours:number;interval_seconds:number;monitors:Monitor[];incidents:Incident[]};
export const STATUS:Record<Status,{label:string;className:string}>={up:{label:'Operativo',className:'up'},down:{label:'Incidente',className:'down'},degraded:{label:'En observación',className:'degraded'},unknown:{label:'Sin datos recientes',className:'unknown'}};
export const number=(v:number|null,unit:string,decimals=0)=>v===null?'—':new Intl.NumberFormat('es-AR',{maximumFractionDigits:decimals,minimumFractionDigits:decimals}).format(v)+unit;
export const date=(s:string|null)=>s?new Date(s).toLocaleString('es-AR',{dateStyle:'short',timeStyle:'short'}):'—';
export const shortDate=(s:string)=>new Date(s).toLocaleString('es-AR',{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'});
export function summarize(monitors:Monitor[]){
 const samples=monitors.reduce((a,m)=>a+m.samples,0), successes=monitors.reduce((a,m)=>a+m.successes,0), n=monitors.reduce((a,m)=>a+m.latency_samples,0), total=monitors.reduce((a,m)=>a+m.latency_total_ms,0);
 return {samples,availability:samples?100*successes/samples:null,latency:n?total/n:null,up:monitors.filter(m=>m.status==='up').length};
}
export function duration(start:string,end:string|null,asOf:string){
 const minutes=Math.max(0,Math.floor((Date.parse(end??asOf)-Date.parse(start))/60000));
 return minutes<60?minutes+' min':Math.floor(minutes/60)+' h '+minutes%60+' min';
}
