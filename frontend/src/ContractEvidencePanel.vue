<script setup lang="ts">
import {ref,watch,computed} from 'vue'
import {api,type ContractEvidenceResult,type ContractBatchResult,type PortableInspection} from './api'
const props=defineProps<{workspaces:string[];changedSource:{workspace:string}|null}>()
const contract=ref('iterative-add-u8-v1')
const workspace=ref(''),language=ref('javascript'),expected=ref(''),result=ref<ContractEvidenceResult|null>(null),checkedWorkspace=ref(''),busy=ref(false),error=ref('')
const freshness=ref<'unchecked'|'matching'|'changed'|'unavailable'>('unchecked'),comparedAt=ref(''),comparing=ref(false)
const batch=ref<ContractBatchResult|null>(null),batchFreshness=ref<'unchecked'|'matching'|'changed'|'unavailable'>('unchecked')
const imported=ref<PortableInspection|null>(null),importing=ref(false),importError=ref(''),importReplayActive=ref(false)
const importReplayStatus=computed(()=>{
  if(!importReplayActive.value||!imported.value)return ''
  if(busy.value)return 'Running'
  if(imported.value.kind==='single'){
    const current=result.value
    if(!current)return 'NotEstablished'
    if(current.status==='RuntimeMismatch')return 'Different'
    if(current.status!=='ReferenceProofAndRuntimeMatch'||freshness.value!=='matching'||!current.portableEvidence)return 'NotEstablished'
    return current.portableEvidence.evidenceId===imported.value.evidenceId?'Matched':'Different'
  }
  const current=batch.value
  if(!current)return 'NotEstablished'
  if(current.status==='RuntimeMismatch')return 'Different'
  if(current.status!=='ReferenceProofAndRuntimeMatch'||batchFreshness.value!=='matching'||!current.portableEvidence)return 'NotEstablished'
  const exact=current.portableEvidence.batchId===imported.value.batchId&&current.portableEvidence.runs.length===3&&
    current.portableEvidence.runs.every(row=>imported.value?.evidenceIds?.[row.identity.language]===row.evidenceId)
  return exact?'Matched':'Different'
})
let sequence=0
const labels:Record<string,string>={ReferenceProofAndRuntimeMatch:'Proof mô hình + runtime khớp',ReferenceModelMismatch:'Mô hình đã khác hợp đồng gốc',ModelProofNotEstablished:'Chưa có proof đúng mô hình',RuntimeMismatch:'Runtime có phản ví dụ',RuntimeNotEstablished:'Runtime chưa có bằng chứng đầy đủ',SourcesChanged:'Mã nguồn thay đổi khi kiểm chứng',Busy:'Đang có lượt kiểm chứng'}
const replayLabels:Record<string,string>={NotRequested:'Không yêu cầu replay',Matched:'Chạy lại cho cùng evidence ID',Different:'Chạy lại cho evidence ID khác',NoCompleteEvidence:'Không đủ bằng chứng để so sánh'}
watch(()=>props.workspaces,list=>{if(!list.includes(workspace.value))workspace.value=list.find(name=>name.includes('conformance'))??list[0]??''},{immediate:true})
watch([workspace,language,contract],()=>{sequence++;importReplayActive.value=false;batch.value=null;batchFreshness.value='unchecked';result.value=null;checkedWorkspace.value='';expected.value='';error.value='';freshness.value='unchecked';comparedAt.value='';comparing.value=false},{flush:'sync'})
async function compare(){
  const captured=result.value,name=checkedWorkspace.value,lang=language.value,previous=captured?.before
  if(!captured?.evidenceId||!previous||!name||name!==workspace.value)return
  const seq=++sequence;comparing.value=true;freshness.value='unchecked';comparedAt.value=''
  try{
    const current=await api.contractSources(name,lang,contract.value)
    if(seq!==sequence||result.value!==captured)return
    freshness.value=current.modelSourceSha===previous.modelSourceSha&&current.implementation.sha256===previous.implementation.sha256&&current.implementation.path===previous.implementation.path?'matching':'changed'
    comparedAt.value=new Date().toISOString()
  }catch{if(seq===sequence)freshness.value='unavailable'}finally{if(seq===sequence)comparing.value=false}
}
watch(()=>props.changedSource,event=>{if(event?.workspace===checkedWorkspace.value){if(batch.value)void compareBatch();else void compare()}})
async function compareBatch(){
  const captured=batch.value,name=checkedWorkspace.value
  if(!captured||captured.status!=='ReferenceProofAndRuntimeMatch'||!name||name!==workspace.value)return
  const seq=++sequence;batchFreshness.value='unchecked'
  try{
    const current=await Promise.all(captured.runs.map(row=>api.contractSources(name,row.language,captured.contract)))
    if(seq!==sequence||batch.value!==captured)return
    batchFreshness.value=captured.runs.every((row,i)=>current[i]?.modelSourceSha===row.before.modelSourceSha&&current[i]?.implementation.sha256===row.before.implementation.sha256&&current[i]?.implementation.path===row.before.implementation.path)?'matching':'changed'
  }catch{if(seq===sequence)batchFreshness.value='unavailable'}
}
async function runBatch(fromImport=false){
  if(busy.value||!workspace.value)return
  importReplayActive.value=fromImport
  const name=workspace.value,chosen=contract.value,seq=++sequence
  busy.value=true;error.value='';result.value=null;batch.value=null;expected.value='';checkedWorkspace.value='';batchFreshness.value='unchecked'
  try{
    const answer=await api.checkContractBatch(name,chosen)
    if(seq!==sequence||workspace.value!==name||contract.value!==chosen)return
    batch.value=answer;checkedWorkspace.value=name
    await compareBatch()
  }catch(e){error.value=e instanceof Error?e.message:String(e)}finally{busy.value=false}
}
function exportBatch(){
  if(!batch.value)return
  const item={schemaVersion:1,evidenceType:'shared-reference-proof-runtime-batch',workspace:checkedWorkspace.value,exportedAt:new Date().toISOString(),sourceComparison:{status:batchFreshness.value},result:batch.value}
  const url=URL.createObjectURL(new Blob([JSON.stringify(item,null,2)+'\n'],{type:'application/json'}))
  const a=document.createElement('a');a.href=url;a.download='contract-batch-'+batch.value.contract+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}
async function run(replay=false,fromImport=false){
  if(busy.value||!workspace.value)return
  importReplayActive.value=fromImport
  const name=workspace.value,lang=language.value,chosen=contract.value,prior=replay?expected.value.trim():null
  if(replay&&!/^[0-9a-fA-F]{64}$/.test(prior??'')){error.value='Nhập evidence ID gồm 64 ký tự hex.';return}
  const seq=++sequence;busy.value=true;error.value='';batch.value=null;batchFreshness.value='unchecked';result.value=null;checkedWorkspace.value='';freshness.value='unchecked';comparedAt.value=''
  try{
    const answer=await api.checkContract(name,lang,prior,chosen)
    if(seq!==sequence||workspace.value!==name||language.value!==lang||contract.value!==chosen)return
    result.value=answer;checkedWorkspace.value=name
    if(!replay&&answer.evidenceId)expected.value=answer.evidenceId
    await compare()
  }catch(e){error.value=e instanceof Error?e.message:String(e)}finally{busy.value=false}
}
async function downloadPortable(){
  const captured=result.value, capturedBatch=batch.value
  if(capturedBatch){
    await compareBatch()
    if(batch.value!==capturedBatch||batchFreshness.value!=='matching'||!capturedBatch.portableEvidence)return
  }else{
    await compare()
    if(result.value!==captured||freshness.value!=='matching'||!captured?.portableEvidence)return
  }
  const envelope=capturedBatch?.portableEvidence??captured?.portableEvidence
  if(!envelope)return
  const id='batchId' in envelope?envelope.batchId:envelope.evidenceId
  const url=URL.createObjectURL(new Blob([JSON.stringify(envelope,null,2)+'\n'],{type:'application/json'}))
  const a=document.createElement('a');a.href=url;a.download='portable-'+id.slice(0,16)+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}
async function inspectFile(event:Event){
  const control=event.target as HTMLInputElement,file=control.files?.[0];control.value=''
  if(!file||busy.value||importing.value)return
  imported.value=null;importReplayActive.value=false;importError.value='';importing.value=true
  try{
    if(file.size>65536)throw new Error('Evidence quá 64 KiB.')
    imported.value=await api.inspectPortable(await file.arrayBuffer())
  }catch(e){importError.value=e instanceof Error?e.message:String(e)}
  finally{importing.value=false}
}
async function replayImported(){
  if(!imported.value||busy.value||importing.value||!workspace.value)return
  contract.value=imported.value.contract
  if(imported.value.kind==='single'){
    if(!imported.value.language||!imported.value.evidenceId)return
    language.value=imported.value.language;expected.value=imported.value.evidenceId
    await run(true,true)
  }else await runBatch(true)
}
function exportEvidence(){
  if(!result.value)return
  const item={schemaVersion:1,evidenceType:'reference-proof-and-runtime',workspace:checkedWorkspace.value,exportedAt:new Date().toISOString(),sourceComparison:{status:freshness.value,comparedAt:comparedAt.value||null},result:result.value}
  const url=URL.createObjectURL(new Blob([JSON.stringify(item,null,2)+'\n'],{type:'application/json'}))
  const a=document.createElement('a');a.href=url;a.download='contract-evidence-'+(result.value.evidenceId?.slice(0,16)??'incomplete')+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}
</script>
<template>
<section id="contract-evidence" class="panel proof-panel">
  <div class="section-heading"><div><span class="eyebrow">REFERENCE PROOF + RUNTIME / REPLAY</span><h2>Bằng chứng tổng hợp</h2></div><span class="badge blocked">Proof mô hình ≠ proof implementation</span></div>
  <p class="hint">Một lượt chạy kiểm chứng mô hình Rattle cố định và đối chiếu toàn bộ 65.536 cặp trên implementation đã chọn. Studio chỉ tạo evidence ID khi cả hai kết quả đúng và cùng snapshot nguồn; replay chạy lại cả hai, không tin vào ID do người dùng nhập. ID là digest, không phải chữ ký chứng nhận.</p>
  <div class="fields"><div><label for="contract-kind">Hợp đồng toán học</label><select id="contract-kind" v-model="contract" :disabled="busy"><option value="iterative-add-u8-v1">Cộng hữu hạn u8</option><option value="euclidean-divrem-u8-v1">Chia Euclid u8</option><option value="interval-overlap-nibble-v1">Giao hai khoảng nửa mở</option><option value="priority-allocation-u8-v1">Phân bổ tài nguyên ưu tiên</option></select></div><div><label for="contract-workspace">Workspace hợp đồng</label><select id="contract-workspace" v-model="workspace" :disabled="busy"><option v-for="w in workspaces" :key="w">{{w}}</option></select></div>
  <div><label for="contract-language">Runtime hợp đồng</label><select id="contract-language" v-model="language" :disabled="busy"><option value="javascript">JavaScript</option><option value="python">Python</option><option value="csharp">C#</option></select></div><button class="primary" :disabled="busy||!workspace" @click="run(false)">{{busy?'Đang kiểm chứng…':'Chạy proof + runtime'}}</button></div>
  <div class="fields"><div><label for="contract-expected">Evidence ID để chạy lại</label><input id="contract-expected" v-model="expected" :disabled="busy" placeholder="64 ký tự hex"/></div><button class="secondary" :disabled="busy||!workspace||!expected" @click="run(true)">Chạy lại và đối chiếu</button></div>
  <p class="hint" v-if="contract==='euclidean-divrem-u8-v1'">Chia Euclid: a=q×b+r, 0≤r&lt;b; runtime trả 256×q+r, b=0 trả null/None.</p>
  <p class="hint" v-if="contract==='interval-overlap-nibble-v1'">Mỗi byte chứa 2 đầu mút từ 0 đến 15. Kiểm chứng độ dài giao hai khoảng nửa mở hợp lệ; runtime trả null/None khi đầu &gt; cuối.</p>
  <p class="hint" v-if="contract==='priority-allocation-u8-v1'">Bảo toàn a=x+y+r, cấp nhu cầu ưu tiên trước rồi nhu cầu thứ hai; mã hoá 65536×x+256×y+r.</p>
  <div class="fields"><button class="secondary" data-testid="contract-batch-run" :disabled="busy||!workspace" @click="runBatch()">Kiểm chứng cả 3 runtime</button><span class="hint">Một proof mới cho cùng model, ba lần kiểm tra độc lập 65.536 cặp. Nếu bất kỳ nguồn hoặc kết quả không khớp, không cấp ID batch.</span></div>
  <div class="proof-result">
    <h3>Evidence portable (CLI / Studio)</h3>
    <p class="hint">Chỉ kiểm tra integrity của file; chưa chạy proof. Chọn workspace tin cậy rồi bấm chạy lại để xác lập kết quả mới.</p>
    <label for="portable-file">Nhập file JSON evidence</label>
    <input id="portable-file" data-testid="portable-input" type="file" accept=".json,application/json" :disabled="busy||importing" @change="inspectFile"/>
    <p v-if="importError" data-testid="portable-error" role="alert" class="notice">{{importError}}</p>
    <div v-if="imported">
      <span class="badge blocked" data-testid="portable-integrity">IntegrityMatchedOnly</span>
      <p class="hint">{{imported.contract}} / {{imported.kind}} / <code>{{imported.batchId??imported.evidenceId}}</code></p>
      <button type="button" class="secondary" :disabled="busy||importing||!workspace" data-testid="portable-replay" @click="replayImported">Chạy lại evidence đã nhập</button>
      <span v-if="importReplayStatus" data-testid="portable-replay-status" :class="['badge',importReplayStatus==='Matched'?'passed':importReplayStatus==='Different'?'failed':'blocked']">{{importReplayStatus}}</span>
    </div>
  </div>
  <p v-if="error" class="notice" role="alert">{{error}}</p>
  <div v-if="batch" class="proof-result" data-testid="contract-batch-result">
    <div class="result-head"><strong>{{checkedWorkspace}} / {{batch.contract}}</strong><span data-testid="contract-batch-status" :class="['badge',batch.status==='ReferenceProofAndRuntimeMatch'&&batchFreshness==='matching'?'passed':batch.status==='RuntimeMismatch'?'failed':'blocked']">{{labels[batch.status]??batch.status}}</span></div>
    <p class="hint">{{batch.detail}}</p>
    <p class="hint">Số lần gọi proof: <strong data-testid="contract-batch-proof-count">{{batch.proofInvocations}}</strong>. Tổng thời gian: {{batch.duration}}.</p>
    <p v-if="batch.modelProof" class="hint">Rattle: {{batch.modelProof.status}} / theorem <code>{{batch.modelProof.theoremSha??'?'}}</code></p>
    <div v-for="row in batch.runs" :key="row.language" class="proof-result" :data-testid="'contract-batch-'+row.language">
      <strong>{{row.language}}</strong> — {{row.runtimeTest?.status??'Chưa kiểm tra'}}
      <p v-if="row.runtimeTest" class="hint">{{row.runtimeTest.checkedPairs}} / {{row.runtimeTest.expectedPairs}} cặp; {{row.runtimeTest.mismatches??'?' }} sai lệch.</p>
      <p v-if="row.runtimeTest?.counterexample" class="notice">a={{row.runtimeTest.counterexample.base}}, b={{row.runtimeTest.counterexample.delta}}, mong đợi {{row.runtimeTest.counterexample.expected??'null'}}, thực tế {{row.runtimeTest.counterexample.actual}}.</p>
      <p v-if="row.evidenceId" class="hint">Evidence ID: <code data-testid="contract-batch-id">{{row.evidenceId}}</code></p>
    </div>
    <span v-if="batch.status==='ReferenceProofAndRuntimeMatch'" data-testid="contract-batch-freshness" :class="['badge',batchFreshness==='matching'?'passed':'blocked']">{{batchFreshness==='matching'?'Ba snapshot khớp':batchFreshness==='changed'?'Nguồn đã thay đổi':batchFreshness==='unavailable'?'Không đối chiếu được':'Chưa đối chiếu'}}</span>
    <button v-if="batch.status==='ReferenceProofAndRuntimeMatch'" class="secondary" :disabled="busy" @click="compareBatch">Đối chiếu ba snapshot</button>
    <button v-if="batch.portableEvidence" class="secondary" data-testid="portable-batch-export" :disabled="busy||batchFreshness!=='matching'" @click="downloadPortable">Xuất evidence portable</button>
    <button class="secondary" @click="exportBatch">Xuất JSON batch</button>
  </div>
  <div v-if="result" class="proof-result">
    <div class="result-head"><strong>{{checkedWorkspace}} / {{result.language}} / {{result.contract}}</strong><span data-testid="contract-status" :class="['badge',result.status==='ReferenceProofAndRuntimeMatch'&&freshness==='matching'?'passed':result.status==='RuntimeMismatch'?'failed':'blocked']">{{labels[result.status]??result.status}}</span></div>
    <p class="hint">{{result.detail}}</p>
    <p data-testid="contract-replay" class="hint">{{replayLabels[result.replayStatus]??result.replayStatus}}</p>
    <p v-if="result.modelProof" class="hint">Rattle: {{result.modelProof.status}} / theorem <code>{{result.modelProof.theoremSha??'?'}}</code></p>
    <p v-if="result.runtimeTest" class="hint">Runtime: {{result.runtimeTest.status}}, đã kiểm tra {{result.runtimeTest.checkedPairs}} / {{result.runtimeTest.expectedPairs}} cặp.</p>
    <p v-if="result.runtimeTest?.counterexample" class="notice">Runtime sai: a={{result.runtimeTest.counterexample.base}}, b={{result.runtimeTest.counterexample.delta}}, mong đợi {{result.runtimeTest.counterexample.expected??'null'}}, thực tế {{result.runtimeTest.counterexample.actual}}.</p>
    <p v-if="result.before" class="hint">Model SHA: <code>{{result.before.modelSourceSha}}</code><br/>Implementation SHA: <code>{{result.before.implementation.sha256}}</code></p>
    <p v-if="result.evidenceId" class="hint">Evidence ID: <code data-testid="contract-id">{{result.evidenceId}}</code></p>
    <div class="fields"><span v-if="result.evidenceId" data-testid="contract-freshness" :class="['badge',freshness==='matching'?'passed':'blocked']">{{freshness==='matching'?'Cả hai snapshot khớp':freshness==='changed'?'Model hoặc implementation đã đổi':freshness==='unavailable'?'Không đối chiếu được':'Chưa đối chiếu'}}</span><button v-if="result.evidenceId" class="secondary" :disabled="comparing||busy" @click="compare">Đối chiếu cả hai SHA</button><button v-if="result.portableEvidence" class="secondary" data-testid="portable-single-export" :disabled="busy||comparing||freshness!=='matching'" @click="downloadPortable">Xuất evidence portable</button><button class="secondary" data-testid="contract-export" @click="exportEvidence">Xuất JSON tổng hợp</button></div>
    <small v-if="comparedAt">Đối chiếu lúc {{comparedAt}}; kiểm tra tại thời điểm này, không giám sát liên tục.</small>
  </div>
</section>
</template>
<style scoped>
code{overflow-wrap:anywhere}#contract-expected{min-width:min(36rem,65vw)}
</style>
