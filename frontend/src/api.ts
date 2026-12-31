export interface PortableEnvelope {schemaVersion:number;evidenceId:string;identity:{contract:string;language:string;[key:string]:unknown}}
export interface PortableBatchEnvelope {schemaVersion:number;kind:'multi-runtime';contract:string;batchId:string;runs:PortableEnvelope[]}
export interface PortableInspection {status:'IntegrityMatchedOnly';kind:'single'|'multi-runtime';contract:string;language:string|null;evidenceId:string|null;batchId:string|null;evidenceIds:Record<string,string>|null}
export interface ContractSources {modelSourceSha:string;implementation:ConformanceSource}
export interface BatchRuntimeEvidence {language:string;before:ContractSources;after:ContractSources|null;runtimeTest:ConformanceResult|null;evidenceId:string|null}
export interface ContractBatchResult {status:string;contract:string;referenceModelSha:string;modelProof:RattleResult|null;runs:BatchRuntimeEvidence[];proofInvocations:number;duration:string;completedAt:string;detail:string;portableEvidence?:PortableBatchEnvelope}
export interface ContractEvidenceResult {status:string;contract:string;language:string;referenceModelSha:string;before:ContractSources|null;after:ContractSources|null;modelProof:RattleResult|null;runtimeTest:ConformanceResult|null;evidenceId:string|null;replayStatus:string;expectedEvidenceId:string|null;completedAt:string;detail:string;portableEvidence?:PortableEnvelope}
export interface ConformanceSource {path:string;sha256:string}
export interface ConformanceResult {status:string;contract:string;language:string;runtimeVersion:string|null;source:ConformanceSource|null;harnessSha:string|null;modelSourceSha:string;expectedPairs:number;checkedPairs:number;mismatches:number|null;counterexample:{base:number;delta:number;expected:number|null;actual:string}|null;outputSha:string|null;exitCode:number|null;duration:string;detail:string|null}
export interface RattleAvailability {ready:boolean;compilerSha:string|null;stage:string|null;upstreamPin:string|null;detail:string|null}
export interface ProofSourceFile {path:string;sha256:string}
export interface ProofSourceSnapshot {sourceSha:string;files:ProofSourceFile[]}
export interface RattleResult {status:string;scope:string;compilerSha:string|null;stage:string|null;sourceSha:string|null;target:string|null;theoremSha:string|null;typingSha:string|null;logPath:string|null;exitCode:number|null;duration:string;detail:string|null;snapshot:ProofSourceSnapshot|null;upstreamPin:string|null}

export interface EngineAvailability { anTTConfigured:boolean; anTTReady:boolean; anTTVersion:string|null; rattleCompilerReady:boolean; detail:string|null }
export interface ProofDiagnostic { kind:string; message:string; line:number|null; column:number|null }
export interface ProofResult {
  assessment:{status:string; verdict:string|null; declarations:number; rejected:number; holes:number; trustClean:boolean; diagnostics:ProofDiagnostic[]; detail:string|null};
  duration:string; exitCode:number|null; outputTruncated:boolean; engineVersion:string|null;
  metrics:{elabMicros:number|null;kernelMicros:number|null;elabPeakBytes:number|null;kernelPeakBytes:number|null;kernelSteps:number|null}|null;
}
export interface WorkspaceFile {path:string;bytes:number}
export interface FileSnapshot {path:string;text:string;revision:string;hasBom:boolean}
export interface FileRevision {revision:string;savedAt:string;bytes:number}
export interface SaveResult {file:FileSnapshot;historyRecorded:boolean}
export class ApiError extends Error {
  constructor(public status:number, message:string){super(message)}
}
const editorQuery=(workspace:string,path?:string)=>new URLSearchParams({workspace,...(path===undefined?{}:{path})}).toString();

export interface Adapter { id:string; kind:string }
export interface Assessment { status:string; total:number|null; passed:number|null; failed:number|null; skipped:number|null }
export interface RunProcess { outcome:string; exitCode:number|null; standardOutput:string; standardError:string; outputTruncated:boolean; duration:string }
export interface Job {
  id:string; workspace:string; adapterId:string; phase:'Queued'|'Running'|'Finished';
  createdAt:string; startedAt:string|null; finishedAt:string|null;
  assessment:Assessment|null; process:RunProcess|null; error:string|null;
}
export interface Health { status:string; formalVerification:string;jobHistoryStorage?:string }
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
  if(!response.ok) throw new ApiError(response.status,response.status===429?'Hàng đợi đang đầy. Thử lại sau.':response.status===400?'Workspace hoặc adapter không hợp lệ.':`Yêu cầu không thành công (HTTP ${response.status}).`);
  return response.json() as Promise<T>;
}
async function inspectPortable(bytes:ArrayBuffer,retry=true):Promise<PortableInspection>{
  if(!token)await session();
  const response=await fetch('/api/contracts/portable-inspect',{method:'POST',cache:'no-store',headers:{'X-Rattle-Session':token,'Content-Type':'application/json'},body:bytes});
  if(response.status===401&&retry){token='';await session();return inspectPortable(bytes,false)}
  if(!response.ok)throw new ApiError(response.status,'Evidence không hợp lệ hoặc không thể kiểm tra.');
  return response.json() as Promise<PortableInspection>
}
export const api = {
  inspectPortable,

  editorProject:(name:string,template?:string)=>request<{name:string}>('/api/editor/project','POST',{name,template:template||null}),
  editorFiles:(workspace:string)=>request<WorkspaceFile[]>('/api/editor/files?'+editorQuery(workspace)),
  editorRead:(workspace:string,path:string)=>request<FileSnapshot>('/api/editor/file?'+editorQuery(workspace,path)),
  editorHistory:(workspace:string,path:string)=>request<FileRevision[]>('/api/editor/history?'+editorQuery(workspace,path)),
  editorSave:(workspace:string,path:string,text:string,revision:string)=>request<SaveResult>('/api/editor/file','PUT',{workspace,path,text,revision}),
  editorCreate:(workspace:string,path:string,text:string)=>request<SaveResult>('/api/editor/file','POST',{workspace,path,text,revision:null}),

  contractSources:(workspace:string,language:string,contract='iterative-add-u8-v1')=>request<ContractSources>('/api/contracts/source?'+new URLSearchParams({workspace,language,contract}).toString()),
  checkContract:(workspace:string,language:string,expectedEvidenceId:string|null,contract='iterative-add-u8-v1')=>request<ContractEvidenceResult>('/api/contracts/check','POST',{workspace,language,expectedEvidenceId,contract}),
  checkContractBatch:(workspace:string,contract:string)=>request<ContractBatchResult>('/api/contracts/batch','POST',{workspace,contract}),
  conformanceSource:(workspace:string,language:string,contract='iterative-add-u8-v1')=>request<ConformanceSource>('/api/conformance/source?'+new URLSearchParams({workspace,language,contract}).toString()),
  checkConformance:(workspace:string,language:string,contract='iterative-add-u8-v1')=>request<ConformanceResult>('/api/conformance/check','POST',{workspace,language,contract}),
  rattleEngine:()=>request<RattleAvailability>('/api/rattle/engine'),
  rattleSource:(workspace:string)=>request<ProofSourceSnapshot>('/api/rattle/source?'+editorQuery(workspace)),
  checkRattle:(workspace:string)=>request<RattleResult>('/api/proofs/rattle','POST',{workspace}),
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
