<script setup lang="ts">
import {ref,watch,onMounted} from 'vue';
import {api,type RattleAvailability,type RattleResult} from './api';
const props=defineProps<{workspaces:string[]}>();
const emit=defineEmits<{availability:[ready:boolean]}>();
const engine=ref<RattleAvailability|null>(null),workspace=ref(''),result=ref<RattleResult|null>(null),busy=ref(false),err=ref('');
const labels:Record<string,string>={CheckedLibrary:'Đã kiểm chứng thư viện',Rejected:'Proof bị từ chối',Indeterminate:'Chưa xác nhận proof',Unavailable:'Chưa cấu hình',Cancelled:'Đã hủy',TimedOut:'Hết thời gian',Busy:'Checker đang bận'};
watch(()=>props.workspaces, w=>{if(!w.includes(workspace.value))workspace.value=w.find(x=>x.includes('rattle'))??w[0]??''},{immediate:true});
async function probe(){try{engine.value=await api.rattleEngine();emit('availability',engine.value.ready)}catch(e){engine.value=null;emit('availability',false);err.value=e instanceof Error?e.message:String(e)}}
onMounted(probe);
async function check(){
  if(busy.value||!engine.value?.ready||!workspace.value)return;
  busy.value=true;result.value=null;err.value='';
  try{result.value=await api.checkRattle(workspace.value)}catch(e){err.value=e instanceof Error?e.message:String(e)}finally{busy.value=false}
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
    <div class="result-head"><div><strong>{{result.target??workspace}}</strong><p>Scope: {{result.scope}} · Exit {{result.exitCode??'—'}}</p></div><span data-testid="rattle-status" :class="['badge',result.status==='CheckedLibrary'?'passed':result.status==='Rejected'?'failed':'blocked']">{{labels[result.status]??result.status}}</span></div>
    <p class="hint" v-if="result.sourceSha">Source SHA-256: <code>{{result.sourceSha}}</code></p>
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
