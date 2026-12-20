export type Status = 'open'|'investigating'|'resolved'|'dismissed';
export type EventRow={id:string;timestamp:string;asset:string;source:string;kind:string;ip:string|null;user:string|null;message:string;severity:number};
export type Alert={id:string;timestamp:string;asset:string;rule:string;score:number;explanation:string;evidence:string[];status:Status};
export type Asset={name:string;first_seen:string;last_seen:string};
export type IncidentRow=Pick<Alert,'id'|'timestamp'|'asset'|'rule'|'score'|'status'>;
export type Detail={incident:{id:string;status:Status;notes:{timestamp:string;text:string}[]};alert:Alert;events:EventRow[]};
export type Page<T>={total:number;items:T[]};
export type Dashboard={counts:Record<string,number>;by_kind:Record<string,number>;by_day:Record<string,number>;by_status:Record<string,number>};
export type Knowledge={mode:string;answer:string;sources:{id:string;title:string;text:string;reference:string}[]};
export async function api<T>(path:string, method='GET', payload?:unknown):Promise<T>{
 const res=await fetch('/api'+path,{method,headers:payload===undefined?{}:{'Content-Type':'application/json'},body:payload===undefined?undefined:JSON.stringify(payload)});
 if(!res.ok){const body=await res.json().catch(()=>({detail:res.statusText}));throw new Error(typeof body.detail==='string'?body.detail:`Request failed (${res.status})`);}
 return res.json() as Promise<T>;
}
