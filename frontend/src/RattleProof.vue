<script setup lang="ts">
import {ref,watch,onMounted} from 'vue';
import {api,type RattleAvailability,type RattleResult} from './api';
const props=defineProps<{workspaces:string[];changedSource:{workspace:string}|null}>();
const emit=defineEmits<{availability:[ready:boolean]}>();
const engine=ref<RattleAvailability|null>(null),workspace=ref(''),result=ref<RattleResult|null>(null),busy=ref(false),err=ref('');
const checkedWorkspace=ref(''),freshness=ref<'unchecked'|'matching'|'changed'|'unavailable'>('unchecked'),comparedAt=ref(''),comparing=ref(false);
let comparison=0;
watch(workspace,()=>{comparison++;result.value=null;checkedWorkspace.value='';freshness.value='unchecked';comparedAt.value='';comparing.value=false},{flush:'sync'});
async function compareSource(){
  const captured=result.value, name=checkedWorkspace.value;
  if(!captured?.sourceSha||!name||name!==workspace.value)return;
  const seq=++comparison; comparing.value=true;freshness.value='unchecked';comparedAt.value='';
  try{const current=await api.rattleSource(name);if(seq!==comparison||result.value!==captured)return;
    freshness.value=current.sourceSha===captured.sourceSha?'matching':'changed';comparedAt.value=new Date().toLocaleString('vi-VN');
  }catch{if(seq===comparison)freshness.value='unavailable'}finally{if(seq===comparison)comparing.value=false}
}
watch(()=>props.changedSource,change=>{if(change?.workspace===checkedWorkspace.value&&result.value?.sourceSha)void compareSource()});
function exportEvidence(){
  if(!result.value?.snapshot)return;
  const artifact={schemaVersion:1,workspace:checkedWorkspace.value,exportedAt:new Date().toISOString(),sourceComparison:{status:freshness.value,comparedAt:comparedAt.value||null},proof:result.value};
  const url=URL.createObjectURL(new Blob([JSON.stringify(artifact,null,2)+'\n'],{type:'application/json'}));
  const anchor=document.createElement('a');anchor.href=url;anchor.download='rattle-proof-'+result.value.snapshot.sourceSha.slice(0,16)+'.json';anchor.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
const labels:Record<string,string>={CheckedLibrary:'Đã kiểm chứng thư viện',Rejected:'Proof bị từ chối',Indeterminate:'Chưa xác nhận proof',Unavailable:'Chưa cấu hình',Cancelled:'Đã hủy',TimedOut:'Hết thời gian',Busy:'Checker đang bận'};
watch(()=>props.workspaces, w=>{if(!w.includes(workspace.value))workspace.value=w.find(x=>x.includes('rattle'))??w[0]??''},{immediate:true});
async function probe(){try{engine.value=await api.rattleEngine();emit('availability',engine.value.ready)}catch(e){engine.value=null;emit('availability',false);err.value=e instanceof Error?e.message:String(e)}}
onMounted(probe);
async function check(){
  if(busy.value||!engine.value?.ready||!workspace.value)return;
  const name=workspace.value; comparison++;busy.value=true;result.value=null;err.value='';freshness.value='unchecked';comparedAt.value='';comparing.value=false;
  try{const answer=await api.checkRattle(name);if(workspace.value!==name)return;checkedWorkspace.value=name;result.value=answer;await compareSource()}catch(e){err.value=e instanceof Error?e.message:String(e)}finally{busy.value=false}
}
</script>
<template>
<section id="rattle-proof" class="panel proof-panel">
  <div class="section-heading"><div><span class="eyebrow">RATTLE / WHOLE LIBRARY</span><h2>Kiểm chứng mã nguồn Rattle</h2></div><span data-testid="rattle-engine" :class="['badge',engine?.ready?'passed':'blocked']">{{engine?.ready?(engine.stage==='final'?'Compiler đã cấu hình':'Compiler candidate đã cấu hình'):'Compiler chưa cấu hình'}}</span></div>
  <p class="hint">Phạm vi: thư viện <code>src/lib.rt</code> cùng src/specs/proofs/lemmas, cú pháp Rattle gốc, UTF-8 LF. Studio tạo rule kiểm chứng toàn bộ, không chạy BUILD.bazel của workspace và không bỏ proof. Không phải chứng nhận compiler hay toàn bộ ứng dụng.</p>
  <p v-if="engine?.compilerSha" class="hint">Compiler SHA-256: <code>{{engine.compilerSha}}</code> · {{engine.stage}}</p>
  <p v-if="engine?.detail" class="hint">{{engine.detail}}</p>
  <p v-if="err" class="notice" role="alert">{{err}}</p>
  <div class="fields"><div><label for="rattle-workspace">Workspace Rattle</label><select id="rattle-workspace" v-model="workspace" :disabled="busy"><option v-for="w in workspaces" :key="w">{{w}}</option></select></div><button class="primary" :disabled="busy||!engine?.ready||!workspace" @click="check">{{busy?'Đang kiểm chứng…':'Kiểm chứng Rattle'}}</button><button class="secondary" :disabled="busy" @click="probe">Kiểm tra compiler</button></div>
  <div v-if="result" class="proof-result">
    <div class="result-head"><div><strong>{{checkedWorkspace}}</strong><p>Scope: {{result.scope}} · Exit {{result.exitCode??'—'}}</p></div><span data-testid="rattle-status" :class="['badge',result.status==='CheckedLibrary'&&freshness==='matching'?'passed':result.status==='Rejected'?'failed':'blocked']">{{labels[result.status]??result.status}}</span></div>
    <p class="hint" v-if="result.sourceSha">Source SHA-256 (ảnh chụp đã kiểm chứng): <code>{{result.sourceSha}}</code></p>
    <div v-if="result.sourceSha" class="fields">
      <span data-testid="rattle-freshness" :class="['badge',freshness==='matching'?'passed':'blocked']">{{freshness==='matching'?'Khớp mã nguồn tại thời điểm so sánh':freshness==='changed'?'Mã nguồn đã đổi — cần kiểm chứng lại':freshness==='unavailable'?'Không đọc được mã nguồn hiện tại':'Chưa đối chiếu mã nguồn'}}</span>
      <button class="secondary" :disabled="comparing||busy" @click="compareSource">Đối chiếu mã nguồn</button>
    </div>
    <button v-if="result.snapshot" class="secondary" data-testid="rattle-export" @click="exportEvidence">Xuất bằng chứng JSON</button>
    <p v-if="comparedAt" class="hint">Đối chiếu lúc {{comparedAt}}. Kết quả chỉ áp dụng cho ảnh chụp có SHA tương ứng, không bảo đảm những thay đổi sau đó.</p>
    <p v-if="result.upstreamPin" class="hint">Upstream pin: <code>{{result.upstreamPin}}</code></p>
    <details v-if="result.snapshot" data-testid="rattle-source-manifest"><summary>Danh sách tệp ảnh chụp ({{result.snapshot.files.length}})</summary><ul><li v-for="file in result.snapshot.files" :key="file.path"><strong>{{file.path}}</strong><br><code>{{file.sha256}}</code></li></ul></details>
    <p class="hint" v-if="result.theoremSha">Theorem: <code>{{result.theoremSha}}</code></p>
    <p class="hint" v-if="result.typingSha">Typing: <code>{{result.typingSha}}</code></p>
    <p class="hint" v-if="result.logPath">Log local: <code>{{result.logPath}}</code></p>
    <pre class="rattle-detail" v-if="result.detail">{{result.detail}}</pre>
  </div>
</section>
</template>
<style scoped>
.proof-result code,.hint code{overflow-wrap:anywhere}.rattle-detail{white-space:pre-wrap;overflow-wrap:anywhere;max-height:360px;overflow:auto;background:#0b1320;padding:12px;border-radius:8px;color:#d3e3ef;font-size:12px}
</style>
