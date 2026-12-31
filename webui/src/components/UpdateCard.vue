<script setup>
// 版本更新卡:打开就检查一次;一键更新作为作业运行(日志在终端),成功后服务自己重启、页面自动刷新。
import { computed, onMounted, ref } from 'vue'
import { store, jobActive, submitJob, togglePin } from '../store.js'
import { getJson } from '../api.js'
import Icon from './Icon.vue'

const CHECK_ERRORS = {
  'not a git clone': '这份代码不是用 git 下载的,不能自动更新',
  'git is not installed': '没有找到 git,装好后才能更新',
  'Not Found': '网页服务还是旧版:关掉再启动一次就能用更新功能',
}
// 键 = kohakumoss.webui.update 的退出码
const UPDATE_ERRORS = {
  3: '更新和你提交过的改动改了同一处代码,没法自动合并。代码已恢复原样。',
  4: '你有还没提交的代码改动,和更新撞在一起了。先提交或撤销它们再更新。代码没有变动。',
  5: '这次更新要替换正在使用的安装包:请关闭网页界面,打开 start.bat 选 10 更新。代码已恢复原样。',
}

const info = ref(null)
const error = ref('')
const checking = ref(false)

async function check() {
  checking.value = true
  error.value = ''
  try {
    info.value = await getJson('/api/v1/update')
  } catch (err) {
    info.value = null
    error.value = CHECK_ERRORS[err.message] || '检查失败,多半是连不上 GitHub · ' + err.message
  } finally {
    checking.value = false
  }
}
onMounted(check)

const mine = computed(() => store.jobs[0]?.kind === 'update')
const updating = computed(() => mine.value && jobActive())
const blocked = computed(() => !updating.value && (jobActive() || store.runs.some(r => r.live)))
const failure = computed(() => mine.value && store.status === 'failed'
  ? UPDATE_ERRORS[store.exit?.code] || '更新没有完成,代码已恢复原样。原因见终端。' : '')
const chip = computed(() => {
  if (store.restartPid) return { cls: 'chip-primary', icon: 'refresh', text: '更新完成,正在重启…' }
  if (updating.value) return { cls: 'chip-primary', icon: 'refresh', text: '正在更新…' }
  if (checking.value) return { cls: 'chip-neutral', icon: 'refresh', text: '检查中…' }
  if (error.value) return { cls: 'chip-error', icon: 'alert', text: '无法检查' }
  if (!info.value) return { cls: 'chip-neutral', icon: 'alert', text: '还没检查' }
  if (info.value.behind) return { cls: 'chip-warning', icon: 'arrowDown', text: '有 ' + info.value.behind + ' 条更新' }
  return { cls: 'chip-success', icon: 'check', text: '已是最新' }
})

async function run() {
  if (await submitJob('/api/v1/jobs/update', {}, '更新') && !store.termPinned) togglePin()
}
</script>

<template>
  <section class="card card-pad update">
    <div class="head">
      <div class="title"><Icon name="download" :size="16" /><h2 class="h2">版本更新</h2></div>
      <span :class="['chip', chip.cls]"><Icon :name="chip.icon" :size="12" />{{ chip.text }}</span>
      <button class="btn btn-sm check" @click="check" :disabled="checking || updating || !!store.restartPid"><Icon name="refresh" :size="14" />检查更新</button>
    </div>

    <p v-if="info" class="line">
      当前版本 <span class="mono strong">{{ info.commit }}</span> · {{ info.date }},更新来自
      <span class="mono strong">{{ info.source }}</span> 的 <span class="mono strong">{{ info.branch }}</span> 分支
    </p>
    <p v-if="error" class="line bad">{{ error }}</p>
    <p v-if="failure" class="line bad">{{ failure }}</p>
    <p v-if="store.restartPid" class="line">网页服务正在重启,一般半分钟内会自动刷新。一直没反应的话,看看启动网页服务的那个窗口。</p>

    <template v-if="info?.behind && !store.restartPid">
      <ul class="commits">
        <li v-for="c in info.commits" :key="c.id"><span class="mono id">{{ c.id }}</span><span class="what">{{ c.title }}</span><span class="date">{{ c.date }}</span></li>
      </ul>
      <div class="foot">
        <button class="btn btn-lg btn-primary" @click="run" :disabled="updating || blocked || !store.env.backend">
          <Icon name="download" :size="15" />{{ updating ? '正在更新…' : '一键更新' }}
        </button>
        <span class="muted note">{{ blocked ? '有任务正在跑,等它结束再更新。' : '你的配置、模型和训练成果不会动;中途失败会自动恢复原样。' }}</span>
      </div>
    </template>
  </section>
</template>

<style scoped>
.update { margin-bottom: 16px; }
.head { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.title { display: flex; align-items: center; gap: 8px; color: var(--primary); }
.check { margin-left: auto; }
.line { margin: 12px 0 0; font-size: 14px; line-height: 22px; color: var(--body); }
.line.bad { color: var(--error-ink); }
.strong { color: var(--ink); }
.commits { list-style: none; margin: 14px 0 0; padding: 0; max-height: 260px; overflow: auto; border: 1px solid var(--hairline); border-radius: var(--r-md); }
.commits li { display: flex; align-items: baseline; gap: 12px; padding: 8px 14px; font-size: 13.5px; line-height: 20px; border-top: 1px solid var(--hairline-soft); }
.commits li:first-child { border-top: none; }
.id, .date { flex: none; font-size: 12.5px; color: var(--faint); }
.what { flex: 1; min-width: 0; color: var(--ink); }
.foot { display: flex; align-items: center; gap: 14px; margin-top: 16px; flex-wrap: wrap; }
.note { font-size: 13.5px; }
</style>
