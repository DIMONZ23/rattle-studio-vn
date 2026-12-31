<script setup lang="ts">
import { computed, ref, watch, onMounted, onUnmounted } from 'vue';
import { api, ApiError, type WorkspaceFile, type FileSnapshot, type FileRevision } from './api';
const props=defineProps<{workspaces:string[]}>();
const emit=defineEmits<{refreshProjects:[];sourceSaved:[workspace:string]}>();
const projectName=ref(''),projectTemplate=ref(''),pendingWorkspace=ref('');
const workspace=ref(''), files=ref<WorkspaceFile[]>([]), path=ref(''), newPath=ref('');
const snapshot=ref<FileSnapshot|null>(null), draft=ref(''), creating=ref(false);
const history=ref<FileRevision[]>([]), busy=ref(false), error=ref(''), message=ref('');
const dirty=computed(()=>creating.value || (snapshot.value!==null && draft.value!==snapshot.value.text));
const editing=computed(()=>creating.value||snapshot.value!==null);
const displayError=(e:unknown)=>e instanceof Error?e.message:String(e);
const clear=()=>{path.value=''; snapshot.value=null; draft.value=''; creating.value=false; history.value=[]; message.value='';error.value=''};
async function selectWorkspace(name:string) {
  if(dirty.value||busy.value)return;
  workspace.value=name;clear();files.value=[];if(!name)return;
  busy.value=true;
  try{files.value=await api.editorFiles(name)}
  catch(e){error.value=displayError(e)}finally{busy.value=false}
}
const selectedWorkspace=computed({get:()=>workspace.value,set:(name:string)=>{void selectWorkspace(name)}});
watch(()=>props.workspaces, list=>{if(pendingWorkspace.value&&list.includes(pendingWorkspace.value)&&!busy.value){const name=pendingWorkspace.value;pendingWorkspace.value='';void selectWorkspace(name)}else if(!workspace.value&&list.length)void selectWorkspace(list[0]!)},{immediate:true});
async function createProject(){
  if(!projectName.value.trim()||dirty.value||busy.value)return;
  busy.value=true;error.value='';
  try {
    const result=await api.editorProject(projectName.value.trim(),projectTemplate.value);
    pendingWorkspace.value=result.name; projectName.value='';projectTemplate.value=''; emit('refreshProjects');
  }catch(e){error.value=displayError(e)}finally{
    busy.value=false;
    if(pendingWorkspace.value&&props.workspaces.includes(pendingWorkspace.value)){
      const name=pendingWorkspace.value;pendingWorkspace.value='';void selectWorkspace(name);
    }
  }
}

async function refreshHistory(){
  if(!snapshot.value)return;
  try { history.value=await api.editorHistory(workspace.value,snapshot.value.path) }
  catch(e){history.value=[];error.value='Không tải được lịch sử: '+displayError(e)}
}
async function openFile(name:string) {
  if(dirty.value||busy.value||!name)return;
  busy.value=true;error.value='';message.value='';
  try{const value=await api.editorRead(workspace.value,name);path.value=value.path;snapshot.value=value;draft.value=value.text;creating.value=false;await refreshHistory()}
  catch(e){error.value=displayError(e)}finally{busy.value=false}
}
function startCreate(){
  if(!workspace.value||dirty.value||busy.value)return;
  clear();creating.value=true;path.value=newPath.value.trim();newPath.value='';
}
async function save() {
  if(!editing.value||!path.value||busy.value||!dirty.value)return;
  busy.value=true;error.value='';message.value='';
  // A textarea can normalize line endings. Preserve uniform CRLF in existing Windows files.
  const source=snapshot.value?.text;
  const text=source?.includes('\r\n')&&!source.replaceAll('\r\n','').includes('\n')
    ?draft.value.replace(/\r?\n/g,'\r\n'):draft.value;
  try{
    const result=creating.value?await api.editorCreate(workspace.value,path.value,text)
      :await api.editorSave(workspace.value,path.value,text,snapshot.value!.revision);
    snapshot.value=result.file;draft.value=result.file.text;path.value=result.file.path;creating.value=false;
    emit('sourceSaved',workspace.value);
    message.value=result.historyRecorded?'Đã lưu vào đĩa.':'Đã lưu vào đĩa, nhưng chưa ghi được lịch sử.';
    try{files.value=await api.editorFiles(workspace.value)}catch(e){error.value=displayError(e)}
    await refreshHistory();
  }catch(e){
    error.value=e instanceof ApiError&&e.status===409
      ?'Xung đột: file đã thay đổi trên đĩa. Bản nháp vẫn được giữ. Hãy sao chép nội dung nếu cần rồi tải lại file.'
      :displayError(e)
  }finally{busy.value=false}
}
async function discardAndReload(){
  if(busy.value)return;
  if(!window.confirm('Bỏ bản nháp chưa lưu và tải lại từ đĩa?'))return;
  if(creating.value){clear();return}
  const selected=path.value;clear();
  await openFile(selected)
}
function beforeUnload(e:BeforeUnloadEvent){if(dirty.value){e.preventDefault();e.returnValue=''}}
onMounted(()=>window.addEventListener('beforeunload',beforeUnload));
onUnmounted(()=>window.removeEventListener('beforeunload',beforeUnload));
</script>

<template>
  <section id="editor" class="panel workspace-editor">
    <div class="section-heading"><div><span class="eyebrow">04 / WORKSPACE</span><h2>Trình soạn thảo dự án</h2></div><span class="count" :class="{red:dirty}">{{dirty?'Chưa lưu':'Local UTF-8'}}</span></div>
    <p class="hint">Chỉ chỉnh sửa file văn bản trong workspace tin cậy. File được lưu trên máy, tối đa 1 MiB mỗi file; danh sách tối đa 1.000 file trong 10.000 mục duyệt.</p>
    <p v-if="error" class="notice" data-testid="editor-error" role="alert">{{error}}</p>
    <p v-if="message" class="hint" data-testid="editor-message" role="status">{{message}}</p>
    <div class="editor-grid">
      <aside class="editor-files">
        <label for="editor-workspace">Dự án</label>
        <select id="editor-workspace" v-model="selectedWorkspace" :disabled="busy||dirty">
          <option value="" disabled>Chọn dự án</option><option v-for="w in workspaces" :key="w" :value="w">{{w}}</option>
        </select>
        <div class="file-toolbar"><label for="new-template">Mẫu dự án</label><select id="new-template" v-model="projectTemplate" :disabled="busy||dirty"><option value="">Trống</option><option value="arithmetic">Công thức số học Rattle</option><option value="loop">Bất biến vòng lặp Rattle</option><option value="conformance">Đối chiếu C#/JS/Python với mô hình Rattle</option><option value="division">Phép chia Euclid C#/JS/Python + proof Rattle</option><option value="interval">Giao khoảng C#/JS/Python + proof Rattle</option><option value="allocation">Phân bổ ưu tiên C#/JS/Python + proof Rattle</option></select></div>
        <div class="file-toolbar"><label for="new-project">Tạo dự án trống</label><input id="new-project" v-model="projectName" placeholder="my-project" :disabled="busy||dirty"/><button class="secondary" :disabled="!projectName.trim()||busy||dirty" @click="createProject">Tạo dự án</button></div>
        <div class="file-toolbar"><label for="new-file">Tạo file mới</label><input id="new-file" v-model="newPath" placeholder="src/main.ts" :disabled="busy||dirty"/><button class="secondary" :disabled="!newPath.trim()||!workspace||busy||dirty" @click="startCreate">Tạo bản nháp</button></div>
        <div class="file-list"><button v-for="f in files" :key="f.path" class="secondary" :class="{selected:f.path===path}" :disabled="busy||dirty" :aria-label="'Mở file '+f.path" @click="openFile(f.path)"><strong>{{f.path}}</strong><small>{{f.bytes}} B</small></button><p class="hint" v-if="!files.length">Không có file hỗ trợ trong dự án.</p></div>
      </aside>
      <div class="editor-main">
        <template v-if="editing">
          <label for="editor-text">{{creating?'File mới: ':''}}{{path}}</label>
          <textarea id="editor-text" data-testid="editor-text" v-model="draft" spellcheck="false" :disabled="busy" maxlength="1048576" aria-label="Nội dung file"></textarea>
          <div class="editor-actions"><button class="primary" data-testid="editor-save" :disabled="busy||!dirty||!path" @click="save">Lưu file</button><button class="secondary" :disabled="busy||!dirty" @click="discardAndReload">Bỏ nháp và tải lại</button></div>
          <p class="hint" v-if="snapshot">Revision: <code>{{snapshot.revision.slice(0,16)}}</code></p>
        </template>
        <div class="empty" v-else><strong>Chọn file để soạn thảo</strong><p>File và revision được đọc trực tiếp từ đĩa.</p></div>
        <details open v-if="snapshot"><summary>Lịch sử lưu ({{history.length}})</summary><ul data-testid="editor-history" class="revision-list"><li v-for="r in history" :key="r.revision+r.savedAt"><code>{{r.revision.slice(0,12)}}</code><small>{{new Date(r.savedAt).toLocaleString('vi-VN')}} · {{r.bytes}} B</small></li></ul></details>
      </div>
    </div>
  </section>
</template>

<style scoped>
.editor-grid{display:grid;grid-template-columns:minmax(170px,260px) 1fr;gap:20px;margin-top:16px}
.editor-files,.editor-main{min-width:0}.editor-files select,.file-toolbar input{width:100%;box-sizing:border-box}
.file-toolbar{display:grid;gap:8px;padding:16px 0}.file-toolbar input{background:#0f1826;color:#eee;border:1px solid #39465a;border-radius:8px;padding:10px}
.file-list{display:grid;gap:6px;max-height:400px;overflow:auto}.file-list button{display:flex;justify-content:space-between;gap:6px;white-space:normal;overflow-wrap:anywhere;text-align:left}.file-list button.selected{border-color:#6ce6ef}
.file-list small,.revision-list small{font-size:11px;color:#a8b9cd;white-space:nowrap}
#editor-text{display:block;width:100%;box-sizing:border-box;min-height:300px;background:#0b1320;color:#e4edf9;border:1px solid #40506a;border-radius:10px;padding:14px;font:14px/1.6 Consolas,monospace;resize:vertical;tab-size:4}
.editor-actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:10px}.revision-list{list-style:none;padding:0;max-height:200px;overflow:auto}.revision-list li{display:flex;gap:10px;justify-content:space-between;padding:7px;border-bottom:1px solid #304058}.editor-main summary{cursor:pointer;color:#9dcee9;margin-top:16px}.editor-main code{overflow-wrap:anywhere}
@media(max-width:850px){.editor-grid{grid-template-columns:1fr}}
</style>
