export interface EngineAvailability { anTTConfigured:boolean; anTTReady:boolean; anTTVersion:string|null; rattleCompilerReady:boolean; detail:string|null }
export interface ProofDiagnostic { kind:string; message:string; line:number|null; column:number|null }
export interface ProofResult {
  assessment:{status:string; verdict:string|null; declarations:number; rejected:number; holes:number; trustClean:boolean; diagnostics:ProofDiagnostic[]; detail:string|null};
  duration:string; exitCode:number|null; outputTruncated:boolean; engineVersion:string|null;
  metrics:{elabMicros:number|null;kernelMicros:number|null;elabPeakBytes:number|null;kernelPeakBytes:number|null;kernelSteps:number|null}|null;
}
export interface Adapter { id:string; kind:string }
export interface Assessment { status:string; total:number|null; passed:number|null; failed:number|null; skipped:number|null }
export interface RunProcess { outcome:string; exitCode:number|null; standardOutput:string; standardError:string; outputTruncated:boolean; duration:string }
export interface Job {
  id:string; workspace:string; adapterId:string; phase:'Queued'|'Running'|'Finished';
  createdAt:string; startedAt:string|null; finishedAt:string|null;
  assessment:Assessment|null; process:RunProcess|null; error:string|null;
}
export interface Health { status:string; formalVerification:string }
let token = '';
let pendingSession:Promise<void>|null = null;
async function session():Promise<void> {
  if (!pendingSession) pendingSession = (async()=>{
    const response=await fetch('/api/session',{cache:'no-store'});
    if (!response.ok) throw new Error('Không thể tạo phiên local.');
    const data: {token:string} = await response.json();
    token=data.token;
  })().finally(()=>{pendingSession=null});
  await pendingSession;
}
async function request<T>(path:string, method='GET', body?:unknown, retry=true):Promise<T> {
  if (!token) await session();
  const response=await fetch(path,{
    method,cache:'no-store',headers:{'X-Rattle-Session':token,...(body!==undefined?{'Content-Type':'application/json'}:{})},
    ...(body!==undefined?{body:JSON.stringify(body)}:{})
  });
  if(response.status===401&&retry) { token=''; await session(); return request<T>(path,method,body,false) }
  if(!response.ok) throw new Error(response.status===429?'Hàng đợi đang đầy. Thử lại sau.':response.status===400?'Workspace hoặc adapter không hợp lệ.':`Yêu cầu không thành công (HTTP ${response.status}).`);
  return response.json() as Promise<T>;
}
export const api = {
  health:()=>request<Health>('/api/health'),
  engine:()=>request<EngineAvailability>('/api/engine'),
  checkProof:(workspace:string,file:string)=>request<ProofResult>('/api/proofs/check','POST',{workspace,file}),
  adapters:()=>request<Adapter[]>('/api/adapters'),
  workspaces:()=>request<string[]>('/api/workspaces'),
  jobs:()=>request<Job[]>('/api/jobs'),
  submit:(workspace:string,adapterId:string)=>request<Job>('/api/jobs','POST',{workspace,adapterId}),
  async cancel(id:string) {
    if(!token) await session();
    const response=await fetch(`/api/jobs/${id}/cancel`,{method:'POST',cache:'no-store',headers:{'X-Rattle-Session':token}});
    if(!response.ok) throw new Error('Không thể hủy tác vụ; có thể tác vụ đã hoàn tất.');
  }
};
