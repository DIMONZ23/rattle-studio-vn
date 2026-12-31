<script setup lang="ts">
import RattleProof from './RattleProof.vue';
import ConformancePanel from './ConformancePanel.vue';
import ContractEvidencePanel from './ContractEvidencePanel.vue';
import WorkspaceEditor from './WorkspaceEditor.vue';
import { computed, onMounted, onUnmounted, ref } from 'vue';
import { api, type Adapter, type Health, type Job, type EngineAvailability, type ProofResult } from './api';
const health=ref<Health|null>(null), adapters=ref<Adapter[]>([]), workspaces=ref<string[]>([]), jobs=ref<Job[]>([]);
const workspace=ref(''), adapter=ref(''), selectedId=ref(''), logTab=ref<'output'|'error'>('output');
const failure=ref(''), busy=ref(false), loading=ref(true);
let timer:ReturnType<typeof setInterval>|undefined;
let polling=false;
let workspaceRequest=0;
const labels:Record<string,string>={'cypress-e2e':'Cypress · E2E','vitest':'Vue / Vitest','maven-test':'Java · Maven / JUnit','node-test':'Node.js · Built-in Test','dotnet-test':'.NET · VSTest','python-unittest':'Python · unittest'};
const statusLabels:Record<string,string>={Queued:'Đang chờ',Running:'Đang chạy',Passed:'Đạt',Failed:'Không đạt',Incomplete:'Chưa hoàn tất',NoEvidence:'Thiếu bằng chứng',Blocked:'Bị chặn',Cancelled:'Đã hủy',TimedOut:'Hết thời gian',Finished:'Hoàn tất'};
const jobStatus=(j:Job)=>j.assessment?.status??j.phase;
const label=(j:Job)=>statusLabels[jobStatus(j)]??jobStatus(j);
const selected=computed(()=>jobs.value.find(j=>j.id===selectedId.value)??null);
const active=computed(()=>jobs.value.filter(j=>j.phase!=='Finished').length);
const passed=computed(()=>jobs.value.filter(j=>j.assessment?.status==='Passed').length);
const failed=computed(()=>jobs.value.filter(j=>j.assessment?.status==='Failed').length);
const logText=computed(()=>logTab.value==='output'?selected.value?.process?.standardOutput:selected.value?.process?.standardError);
const displayTime=(value:string)=>new Date(value).toLocaleTimeString('vi-VN',{hour:'2-digit',minute:'2-digit',second:'2-digit'});
const duration=(j:Job)=>j.startedAt&&j.finishedAt?((new Date(j.finishedAt).getTime()-new Date(j.startedAt).getTime())/1000).toFixed(2)+' s':'—';
const engine=ref<EngineAvailability|null>(null),proofWorkspace=ref(''),proofFile=ref('Lib.antt');
const rattleReady=ref(false);
const changedSource=ref<{workspace:string}|null>(null);
const proofResult=ref<ProofResult|null>(null),proofTarget=ref(''),proofError=ref(''),proofBusy=ref(false);
const proofLabels:Record<string,string>={AcceptedClean:'Được AnTT chấp nhận',AcceptedWithTrust:'Chấp nhận có giả định',Incomplete:'Proof chưa hoàn tất',Rejected:'Bị AnTT từ chối',Indeterminate:'Chưa đủ bằng chứng',Unavailable:'Checker chưa sẵn sàng',Cancelled:'Đã hủy',TimedOut:'Hết thời gian',Busy:'Checker đang bận'};
async function checkProof(){
  if(proofBusy.value||!engine.value?.anTTReady)return;
  proofBusy.value=true; proofResult.value=null; proofError.value='';
  const workspace=proofWorkspace.value, file=proofFile.value.trim();
  proofTarget.value=workspace+'/'+file;
  try{proofResult.value=await api.checkProof(workspace,file)}catch(e){proofError.value=e instanceof Error?e.message:String(e)}
  finally{proofBusy.value=false}
}
async function refreshProjects() {
  // A delayed initial list/refresh must not overwrite a newer list fetched after creation.
  const request=++workspaceRequest;
  try {
    const list=await api.workspaces();
    if(request!==workspaceRequest)return;
    workspaces.value=list;
    if(!list.includes(proofWorkspace.value))proofWorkspace.value=list.find(x=>x.includes("antt"))??list[0]??"";
    if(!list.includes(workspace.value))workspace.value=list[0]??"";
  }catch(e){if(request===workspaceRequest)failure.value=e instanceof Error?e.message:String(e)}
}
async function load() {
  loading.value=true; failure.value='';
  try {
    const [h,a,j,e]=await Promise.all([api.health(),api.adapters(),api.jobs(),api.engine(),refreshProjects()]);
    health.value=h; adapters.value=a; jobs.value=j; engine.value=e;
    if(!a.some(x=>x.id===adapter.value)) adapter.value=a.find(x=>x.id==='node-test')?.id??a[0]?.id??'';
    if(!j.some(x=>x.id===selectedId.value)) selectedId.value=j[0]?.id??'';
  } catch(e) { failure.value=e instanceof Error?e.message:String(e); health.value=null }
  finally { loading.value=false }
}
async function refresh() {
  if(polling)return; polling=true;
  try { [jobs.value,health.value]=await Promise.all([api.jobs(),api.health()]); if(!jobs.value.some(j=>j.id===selectedId.value)) selectedId.value=jobs.value[0]?.id??'' }
  catch(e) { failure.value=e instanceof Error?e.message:String(e) }
  finally { polling=false }
}
async function submit() {
  if(!workspace.value||!adapter.value||busy.value)return;busy.value=true;failure.value='';
  try {
    const job=await api.submit(workspace.value,adapter.value);
    jobs.value=[job,...jobs.value.filter(j=>j.id!==job.id)]; selectedId.value=job.id;logTab.value='output';
    await refresh();
  }catch(e){failure.value=e instanceof Error?e.message:String(e)}finally{busy.value=false}
}
async function cancel() {
  if(!selected.value||selected.value.phase==='Finished'||busy.value)return;busy.value=true;failure.value='';
  try{await api.cancel(selected.value.id);await refresh()}catch(e){failure.value=e instanceof Error?e.message:String(e)}finally{busy.value=false}
}
function pick(id:string) { selectedId.value=id;logTab.value='output' }
onMounted(async()=>{await load();timer=setInterval(()=>{if(active.value>0)void refresh()},500)});
onUnmounted(()=>{if(timer)clearInterval(timer)});
</script>

<template>
  <div class="studio">
    <aside class="sidebar">
      <div class="brand"><div class="brand-mark" aria-hidden="true">R<span>.</span></div><div><strong>RATTLE</strong><small>STUDIO / VN</small></div></div>
      <div class="side-title">WORKBENCH</div>
      <a href="#dashboard" class="nav active"><span aria-hidden="true">◈</span> Tổng quan</a>
      <a href="#run" class="nav"><span aria-hidden="true">▷</span> Kiểm thử</a>
      <a href="#results" class="nav"><span aria-hidden="true">≡</span> Kết quả</a>
      <a href="#proofs" class="nav"><span aria-hidden="true">⊢</span> Proof AnTT</a>
      <a href="#rattle-proof" class="nav"><span aria-hidden="true">◇</span> Proof Rattle</a>
      <a href="#editor" class="nav"><span aria-hidden="true">✎</span> Soạn thảo</a>
      <div class="side-bottom"><div class="mini-dot" :class="{good:health?.status==='ready'}"></div><div><strong>Local workspace</strong><small>Không gửi code lên cloud</small></div></div>
    </aside>
    <main>
      <header class="topbar"><div><span class="eyebrow">RATTLE STUDIO / WORKSPACE</span><h1>Trung tâm kiểm chứng</h1><p>Quản lý và theo dõi các tác vụ kiểm thử trên máy của anh.</p></div><div class="system-state"><span class="mini-dot" :class="{good:health?.status==='ready'}"></span>{{health?.status==='ready'?'API đã kết nối':'API chưa sẵn sàng'}}</div></header>
      <section id="dashboard" class="hero">
        <div><span class="eyebrow cyan">LOCAL-FIRST ENGINE</span><h2>Kiểm thử nhanh.<br />Kết quả minh bạch.</h2><p>Chạy các adapter đã cấu hình, xem trực tiếp log và kết quả. Không nhầm lẫn giữa kiểm thử và chứng minh hình thức.</p></div>
        <div class="engine"><span class="eyebrow">FORMAL VERIFICATION</span><strong data-testid="formal-status"><span class="warning-dot"></span>{{rattleReady?'Đã cấu hình Rattle':health?.formalVerification==='unavailable'?'Chưa sẵn sàng':'Chưa xác nhận'}}</strong><small>Kiểm chứng theo thư viện · Không chứng nhận toàn bộ chương trình</small></div>
      </section>
      <div class="stats"><article><span>ĐANG XỬ LÝ</span><strong>{{active}}</strong><small>Tác vụ chờ hoặc đang chạy</small></article><article><span>ĐẠT</span><strong class="green">{{passed}}</strong><small>Kiểm thử thành công</small></article><article><span>KHÔNG ĐẠT</span><strong class="red">{{failed}}</strong><small>Kiểm thử phát hiện lỗi</small></article><article><span>TỔNG TÁC VỤ</span><strong>{{jobs.length}}</strong><small>Kết quả đã ghi nhận</small></article></div>
      <section id="run" class="panel run-panel">
        <div class="section-heading"><div><span class="eyebrow">01 / EXECUTE</span><h2>Chạy kiểm thử</h2></div><button class="secondary" @click="load" :disabled="loading">↻ Làm mới</button></div>
        <p v-if="failure" class="notice" role="alert">{{failure}}</p>
        <div class="fields">
          <div><label for="workspace">Workspace tin cậy</label><select id="workspace" v-model="workspace" :disabled="loading"><option value="" disabled>Chọn workspace</option><option v-for="w in workspaces" :key="w" :value="w">{{w}}</option></select></div>
          <div><label for="adapter">Framework / adapter</label><select id="adapter" v-model="adapter" :disabled="loading"><option value="" disabled>Chọn adapter</option><option v-for="a in adapters" :key="a.id" :value="a.id">{{labels[a.id]??a.id}}</option></select></div>
          <button class="primary" @click="submit" :disabled="loading||busy||!workspace||!adapter">▷ Chạy kiểm thử</button>
        </div>
        <p v-if="!loading&&!workspaces.length" class="hint">Thêm project con vào thư mục workspace được cấu hình, sau đó làm mới.</p>
      </section>
      <section id="results" class="results-grid">
        <div class="panel history"><div class="section-heading"><div><span class="eyebrow">02 / HISTORY</span><h2>Lịch sử tác vụ</h2></div><span class="count">{{jobs.length}} job</span></div>
          <p class="hint" v-if="health?.jobHistoryStorage">{{health.jobHistoryStorage==='persistent'?'Lịch sử đã hoàn thành được lưu trên máy.':'Không thể lưu lịch sử trên đĩa. Kết quả phiên này vẫn hiển thị.'}}</p>
          <div v-if="!jobs.length" class="empty"><div>◉</div><strong>Chưa có tác vụ</strong><p>Chọn workspace và bắt đầu lần kiểm thử đầu tiên.</p></div>
          <button v-for="j in jobs" :key="j.id" :class="['job-row',{selected:j.id===selectedId}]" @click="pick(j.id)" :aria-label="'Mở '+j.workspace">
            <div class="job-info"><strong>{{j.workspace}}</strong><small>{{labels[j.adapterId]??j.adapterId}} · {{displayTime(j.createdAt)}}</small></div><span :class="['badge',jobStatus(j).toLowerCase()]">{{label(j)}}</span>
          </button>
        </div>
        <div class="panel details"><div class="section-heading"><div><span class="eyebrow">03 / INSPECT</span><h2>Kết quả chi tiết</h2></div><button v-if="selected&&selected.phase!=='Finished'" class="danger" :disabled="busy" @click="cancel">Hủy tác vụ</button></div>
          <template v-if="selected">
            <div class="result-head"><div><strong>{{selected.workspace}}</strong><p>{{labels[selected.adapterId]??selected.adapterId}} · {{duration(selected)}}</p></div><span data-testid="job-status" :class="['badge',jobStatus(selected).toLowerCase()]">{{label(selected)}}</span></div>
            <div class="counts"><div>Tổng<strong>{{selected.assessment?.total??'—'}}</strong></div><div>Đạt<strong class="green">{{selected.assessment?.passed??'—'}}</strong></div><div>Không đạt<strong class="red">{{selected.assessment?.failed??'—'}}</strong></div><div>Bỏ qua<strong>{{selected.assessment?.skipped??'—'}}</strong></div></div>
            <div class="console"><div class="console-tabs"><button :class="{chosen:logTab==='output'}" @click="logTab='output'">Thông thường</button><button :class="{chosen:logTab==='error'}" @click="logTab='error'">Lỗi</button><span>EXIT {{selected.process?.exitCode??'—'}}</span></div><pre data-testid="job-console">{{logText||selected.error||(selected.phase!=='Finished'?'Đang chờ kết quả tiến trình…':'Không có log trong luồng này.')}}</pre><p v-if="selected.process?.outputTruncated" class="hint">Log đã bị giới hạn kích thước.</p></div>
          </template>
          <div v-else class="empty"><strong>Chọn một tác vụ để xem kết quả.</strong><p>Thông tin kiểm thử và log sẽ hiện tại đây.</p></div>
        </div>
      </section>
      <section id="proofs" class="panel proof-panel">
        <div class="section-heading"><div><span class="eyebrow">04 / FORMAL CHECKER</span><h2>Kiểm chứng kiểu và chứng minh AnTT</h2></div><span data-testid="antt-engine" :class="['badge',engine?.anTTReady?'passed':'blocked']">{{engine?.anTTReady?'AnTT đã kết nối':'AnTT chưa sẵn sàng'}}</span></div>
        <p class="hint">Kiểm tra tệp <code>.antt</code> bằng checker thật, không sử dụng cache hoặc tùy chọn cho phép proof hole. Compiler Rattle đầy đủ vẫn là bước riêng.</p>
        <p v-if="engine?.anTTVersion" class="engine-version">{{engine.anTTVersion}}</p>
        <p v-if="proofError" role="alert" class="notice">{{proofError}}</p>
        <div class="fields">
          <div><label for="proof-workspace">Workspace AnTT</label><select id="proof-workspace" v-model="proofWorkspace" :disabled="proofBusy"><option value="" disabled>Chọn workspace</option><option v-for="w in workspaces" :key="w" :value="w">{{w}}</option></select></div>
          <div><label for="proof-file">Tệp proof tương đối</label><input id="proof-file" v-model="proofFile" :disabled="proofBusy" placeholder="Lib.antt" /></div>
          <button class="primary" @click="checkProof" :disabled="proofBusy||!engine?.anTTReady||!proofWorkspace||!proofFile">{{proofBusy?'Đang kiểm chứng…':'Kiểm chứng AnTT'}}</button>
        </div>
        <div v-if="proofResult" class="proof-result">
          <div class="result-head"><div><strong>{{proofTarget}}</strong><p>Verdict: {{proofResult.assessment.verdict??'—'}} · Exit {{proofResult.exitCode??'—'}}</p></div><span data-testid="proof-status" :class="['badge',proofResult.assessment.status==='AcceptedClean'?'passed':proofResult.assessment.status==='Rejected'?'failed':'blocked']">{{proofLabels[proofResult.assessment.status]??proofResult.assessment.status}}</span></div>
          <div class="counts"><div>Khai báo<strong>{{proofResult.assessment.declarations}}</strong></div><div>Bị từ chối<strong class="red">{{proofResult.assessment.rejected}}</strong></div><div>Hole<strong>{{proofResult.assessment.holes}}</strong></div><div>Trust<strong>{{proofResult.assessment.trustClean?'Clean':'Có giả định'}}</strong></div></div>
          <div v-if="proofResult.metrics" class="counts proof-metrics"><div>Elaboration µs<strong>{{proofResult.metrics.elabMicros??'—'}}</strong></div><div>Kernel µs<strong>{{proofResult.metrics.kernelMicros??'—'}}</strong></div><div>Kernel steps<strong>{{proofResult.metrics.kernelSteps??'—'}}</strong></div><div>Kernel peak B<strong>{{proofResult.metrics.kernelPeakBytes??'—'}}</strong></div></div>
          <p v-if="proofResult.assessment.detail" class="hint">{{proofResult.assessment.detail}}</p>
          <ul v-if="proofResult.assessment.diagnostics.length" class="diagnostics"><li v-for="(d,i) in proofResult.assessment.diagnostics" :key="i"><strong>{{d.kind}} · {{d.line??'—'}}:{{d.column??'—'}}</strong><span>{{d.message}}</span></li></ul>
          <small class="hint">Verdict là của tệp AnTT được chọn và phạm vi trust được báo cáo, không phải chứng minh toàn bộ ứng dụng Rattle.</small>
        </div>
      </section>
      <RattleProof :workspaces="workspaces" :changed-source="changedSource" @availability="rattleReady=$event" />
      <ConformancePanel :workspaces="workspaces" :changed-source="changedSource" />
      <ContractEvidencePanel :workspaces="workspaces" :changed-source="changedSource" />
      <WorkspaceEditor :workspaces="workspaces" @refresh-projects="refreshProjects" @source-saved="changedSource={workspace:$event}" />
      <footer>Rattle Studio VN · Research preview · <span>Test PASS không đồng nghĩa Formal Proof.</span></footer>
    </main>
  </div>
</template>
