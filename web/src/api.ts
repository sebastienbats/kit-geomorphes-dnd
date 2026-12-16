export const j=(p:string)=>fetch(p).then(r=>{if(!r.ok)throw new Error(p);return r.json()});
export const post=(p:string,b?:any)=>fetch(p,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(b||{})}).then(r=>r.json());
export const img=(p:string)=>p;
export function rotEdges(e:any[],k:number){for(let i=0;i<k%4;i++){const[H,D,B,G]=e;e=[G,H,D,B];}return e;}
