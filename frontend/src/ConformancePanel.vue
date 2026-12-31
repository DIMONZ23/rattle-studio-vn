<script setup lang="ts">
import {ref,watch} from 'vue'
import {api,type ConformanceResult} from './api'
const props=defineProps<{workspaces:string[];changedSource:{workspace:string}|null}>()
const languages={javascript:{label:'JavaScript / Node.js',path:'implementation.mjs',signature:'export function iterativeAdd(a, b)'},python:{label:'Python',path:'implementation.py',signature:'def iterative_add(a, b):'},csharp:{label:'C# / .NET 10 SDK',path:'implementation.cs',signature:'public static int? Implementation.IterativeAdd(int a, int b)'}}
const language=ref<keyof typeof languages>('javascript'),workspace=ref(''),result=ref<ConformanceResult|null>(null),checkedWorkspace=ref(''),busy=ref(false),comparing=ref(false),error=ref('')
const freshness=ref<'unchecked'|'matching'|'changed'|'unavailable'>('unchecked'),comparedAt=ref('')
let sequence=0
const labels:Record<string,string>={MatchedFiniteDomain:'Khớp toàn bộ miền hữu hạn',Mismatch:'Không khớp công thức',NoEvidence:'Thiếu kết quả hợp lệ',ExecutionFailed:'Lỗi khi thực thi',Unavailable:'Thiếu toolchain',Busy:'Đang có lượt kiểm tra',Cancelled:'Đã hủy',TimedOut:'Hết thời gian'}
watch(()=>props.workspaces,list=>{if(!list.includes(workspace.value))workspace.value=list.find(name=>name.includes('conformance'))??list[0]??''},{immediate:true})
watch([workspace,language],()=>{sequence++;result.value=null;freshness.value='unchecked';comparedAt.value='';comparing.value=false;checkedWorkspace.value='';error.value=''},{flush:'sync'})
async function compare(){
  const captured=result.value,name=checkedWorkspace.value,lang=language.value
  if(!captured?.source?.sha256||!name||name!==workspace.value)return
  const seq=++sequence;comparing.value=true;freshness.value='unchecked';comparedAt.value=''
  try{const current=await api.conformanceSource(name,lang);if(seq!==sequence||result.value!==captured)return;freshness.value=current.sha256===captured.source.sha256?'matching':'changed';comparedAt.value=new Date().toISOString()}
  catch{if(seq===sequence)freshness.value='unavailable'}finally{if(seq===sequence)comparing.value=false}
}
watch(()=>props.changedSource,change=>{if(change?.workspace===checkedWorkspace.value)void compare()})
async function check(){
  if(busy.value||!workspace.value)return
  const name=workspace.value,lang=language.value
  const seq=++sequence;busy.value=true;error.value='';result.value=null;freshness.value='unchecked';comparedAt.value=''
  try{const response=await api.checkConformance(name,lang);if(seq!==sequence||workspace.value!==name||language.value!==lang)return;result.value=response;checkedWorkspace.value=name;await compare()}
  catch(e){error.value=e instanceof Error?e.message:String(e)}finally{busy.value=false}
}
function exportEvidence(){
  if(!result.value?.source)return
  const payload={schemaVersion:1,evidenceType:'finite-runtime-conformance',workspace:checkedWorkspace.value,exportedAt:new Date().toISOString(),sourceComparison:{status:freshness.value,comparedAt:comparedAt.value||null},result:result.value}
  const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)+'\n'],{type:'application/json'}))
  const a=document.createElement('a');a.href=url;a.download='conformance-'+result.value.source.sha256.slice(0,16)+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}
</script>
<template>
<section id="conformance" class="panel proof-panel">
  <div class="section-heading"><div><span class="eyebrow">FINITE RUNTIME CONFORMANCE</span><h2>Đối chiếu công thức đa ngôn ngữ</h2></div><span class="badge blocked">Runtime test ≠ Formal proof</span></div>
  <p class="hint">Hợp đồng <code>iterative-add-u8-v1</code>: với 0 ≤ a,b ≤ 255, trả a+b nếu tổng ≤255, ngược lại trả null/None. Oracle của Studio so sánh 65.536 cặp có thứ tự. Không chứng minh C#, JavaScript hoặc Python bằng Rattle; chỉ kiểm tra triển khai cụ thể trên miền hữu hạn. Chỉ chạy mã local tin cậy.</p>
  <p class="hint">Tạo mẫu “Đối chiếu C#/JS/Python với mô hình Rattle” ở Workspace Editor; có thể chạy proof riêng cho mã mô hình trong mục Rattle.</p>
  <div class="fields"><div><label for="conformance-workspace">Workspace đối chiếu</label><select id="conformance-workspace" v-model="workspace" :disabled="busy"><option v-for="w in workspaces" :key="w">{{w}}</option></select></div><div><label for="conformance-language">Ngôn ngữ thực thi</label><select id="conformance-language" v-model="language" :disabled="busy"><option v-for="(entry,key) in languages" :key="key" :value="key">{{entry.label}}</option></select></div>
    <button class="primary" :disabled="busy||!workspace" @click="check">{{busy?'Đang chạy…':'Đối chiếu 65.536 cặp'}}</button></div>
  <p class="hint">Tệp <code>{{languages[language].path}}</code> tại gốc workspace; giao diện: <code>{{languages[language].signature}}</code>. C# cần .NET SDK 10; Node/Python cần cài runtime.</p>
  <p v-if="error" role="alert" class="notice">{{error}}</p>
  <div v-if="result" class="proof-result">
    <div class="result-head"><div><strong>{{checkedWorkspace}} / {{result.language}}</strong><p>Runtime: {{result.runtimeVersion??'?'}}</p></div><span data-testid="conformance-status" :class="['badge',result.status==='MatchedFiniteDomain'&&freshness==='matching'?'passed':result.status==='Mismatch'?'failed':'blocked']">{{labels[result.status]??result.status}}</span></div>
    <div class="counts"><div>Đã đối chiếu<strong data-testid="conformance-count">{{result.checkedPairs}} / {{result.expectedPairs}}</strong></div><div>Sai<strong>{{result.mismatches??'?'}}</strong></div></div>
    <p v-if="result.counterexample" data-testid="conformance-counterexample" class="notice">Phản ví dụ runtime: a={{result.counterexample.base}}, b={{result.counterexample.delta}}, mong đợi {{result.counterexample.expected??'null'}}, thực tế {{result.counterexample.actual}}.</p>
    <p v-if="result.source" class="hint">Source SHA-256: <code>{{result.source.sha256}}</code></p>
    <p v-if="result.harnessSha" class="hint">Harness SHA-256: <code>{{result.harnessSha}}</code></p>
    <p v-if="result.outputSha" class="hint">Output SHA-256: <code>{{result.outputSha}}</code></p>
    <p class="hint">Mô hình Rattle tham chiếu: <code>{{result.modelSourceSha}}</code> (không có nghĩa lượt test này tự chạy proof).</p>
    <div v-if="result.source" class="fields"><span data-testid="conformance-freshness" :class="['badge',freshness==='matching'?'passed':'blocked']">{{freshness==='matching'?'Khớp tại thời điểm đối chiếu':freshness==='changed'?'Mã nguồn đã đổi — cần chạy lại':freshness==='unavailable'?'Không đọc được mã nguồn':'Chưa đối chiếu SHA'}}</span><button class="secondary" :disabled="busy||comparing" @click="compare">Đối chiếu SHA</button><button data-testid="conformance-export" class="secondary" @click="exportEvidence">Xuất JSON đối chiếu</button></div>
    <small v-if="comparedAt">Đối chiếu lúc {{comparedAt}}; không giám sát thay đổi bên ngoài Studio liên tục.</small>
    <pre class="conformance-detail" v-if="result.detail">{{result.detail}}</pre>
  </div>
</section>
</template>
<style scoped>
code{overflow-wrap:anywhere}.conformance-detail{white-space:pre-wrap;overflow-wrap:anywhere;max-height:260px;overflow:auto;background:#0b1320;padding:12px;border-radius:8px;color:#d3e3ef;font-size:12px}
</style>
