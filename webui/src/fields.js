// 训练表单字段表:key 是 scripts/train/moss.py 的旋钮名(KNOB 或 KNOB.字段),
// type 决定控件与提交格式:lines=每行一项的列表,list=逗号分隔,json=JSON 文本,
// layer:<组>=预设层选择(configs/moss/<组>/),kwargs=把字典旋钮在预设层里写出的键逐个铺成行,
// 其余与 FieldRow 控件同名。

const opt = (...vs) => vs.map(v => ({ v }))

// ALGO_KWARGS 各键(LyCORIS 参数名)的中文名与说明;没登记的键直接显示参数名
export const KWARG_INFO = {
  factor: { label: 'Factor 分解系数', hint: 'LoKr 把大矩阵拆成一小一大两块,这里定小块的边长;越小文件越大、学得越细,-1 = 自动拆成接近正方形' },
  full_matrix: { label: '全矩阵', hint: '两块都不再压缩,此时维度不起作用;维度填得很大(如 10000)时效果等于已打开' },
  decompose_both: { label: '两块都分解', hint: '小块也按维度压缩;维度够小时才生效,打开全矩阵后无效' },
  use_tucker: { label: 'Tucker 分解', hint: '只对卷积层起作用' },
  use_scalar: { label: '可训练缩放', hint: '给每层多加一个可以学习的强度系数' },
  rank_dropout_scale: { label: 'Rank Dropout 补偿', hint: '随机丢弃后把剩下的按比例放大;Dropout 的 rank 大于 0 时才有用' },
  constraint: { label: '旋转约束', hint: '限制 OFT 旋转的幅度;0 = 不限制' },
  rescaled: { label: '可训练缩放', hint: '给 OFT 多加一组可以学习的缩放系数' },
}

export const GROUPS = [
  {
    key: 'basic', eyebrow: 'BASIC', title: '基础',
    fields: [
      { label: '训练算法', key: 'algo', type: 'layer:algo', hint: 'full = 全量微调' },
      { label: '显存档位', key: 'vram', type: 'layer:vram', hint: '按显卡显存选;auto 由内存规划器挑' },
      { label: '计算精度', key: 'precision', type: 'layer:precision', hint: '20 系及更老的卡用 fp16' },
      { label: '运行名', key: 'RUN_NAME', type: 'text', hint: '输出子目录与配置文件名' },
      { label: '输出目录', key: 'OUTPUT_DIR', type: 'path' },
      { label: '总步数', key: 'STEPS', type: 'num' },
      { label: '省内存模式', key: 'lowRam', type: 'toggle', special: true, hint: '内存 < 32 GB 建议:底模 int8、关闭训练中采样' },
    ],
    adv: [],
  },
  {
    key: 'model', eyebrow: 'MODEL', title: '模型',
    fields: [
      { label: '模型权重', key: 'WEIGHTS', type: 'path', suggest: 'weights', ph: '选择或输入路径', hint: 'ComfyUI models 目录(diffusion_models/ text_encoders/ vae/)或 HF 目录(transformer/ text_encoder/ vae/)' },
      { label: '变体', key: 'VARIANT', type: 'seg', options: opt('base', 'sft') },
      { label: '冻结前 N 个块', key: 'FREEZE_BLOCKS', type: 'num', hint: '0 = 不冻结;共 42 块,如 20 = 只训练 layers.20 起' },
    ],
    adv: [
      { label: 'DiT 文件', key: 'TRANSFORMER', type: 'path', suggest: 'diffusion_models', ph: '自动', hint: '留空按 WEIGHTS 自动找;也可填路径' },
      { label: '文本编码器', key: 'TEXT_ENCODER', type: 'path', suggest: 'text_encoders', ph: '自动', hint: '留空按 WEIGHTS 自动找;也可填路径' },
      { label: 'VAE', key: 'VAE', type: 'path', suggest: 'vae', ph: '自动', hint: '留空按 WEIGHTS 自动找;也可填路径' },
      { label: '文本编码器放置', key: 'TEXT_ENCODE.memory', type: 'select', options: opt('auto', 'resident', 'offload', 'ring') },
      { label: '训练 text refiner', key: 'TRAIN_TEXT_REFINER', type: 'toggle' },
    ],
  },
  {
    key: 'dataset', eyebrow: 'DATASET', title: '数据集', custom: 'datasets',
    fields: [
      { label: '数据格式', key: 'data', type: 'layer:data' },
      { label: '分辨率模式', key: 'RESOLUTION_MODE', type: 'select', options: opt('resize', 'bucket', 'shifted_square', 'square_crop') },
      { label: '目标面积', key: 'TARGET_AREA', type: 'pixels', hint: '宽,高 如 1024,1024 / 1536,1536;也可直接写像素数' },
      { label: '组批方式', key: 'BATCHING', type: 'select', options: opt('tokens', 'tokens_ffd', 'count'), hint: 'count = 按张数组批(用下面的批大小);tokens = 按 token 上限拼批' },
      { label: '批大小', key: 'BATCH_SIZE', type: 'num', hint: '每卡每批几张图;仅组批方式为 count 时生效' },
      { label: '每批 token 上限', key: 'MAX_TOKENS', type: 'num', hint: '组批方式为 tokens / tokens_ffd 时生效' },
      { label: '打乱标签', key: 'CAPTION.shuffle', type: 'toggle' },
      { label: '标签丢弃率', key: 'CAPTION.tag_dropout', type: 'num' },
      { label: '空提示概率', key: 'TEXT_DROP', type: 'num' },
    ],
    adv: [
      { label: '缓存目录', key: 'CACHE_DIR', type: 'path', ph: '留空 = <数据集>/cache' },
      { label: '缓存精度', key: 'CACHE_DTYPE', type: 'select', options: opt('bf16', 'fp8') },
      { label: '水平翻转', key: 'FLIP', type: 'toggle' },
      { label: '超长样本', key: 'OVERLONG', type: 'select', options: opt('drop', 'truncate_text', 'drop_tokens') },
      { label: '加载进程数', key: 'NUM_WORKERS', type: 'num' },
    ],
  },
  {
    key: 'adapter', eyebrow: 'ADAPTER', title: '网络', hideFor: 'full',
    fields: [
      { label: '注入位置', key: 'PRESET', type: 'select', options: opt('attn', 'attn-mlp', 'full-block', 'all') },
      { label: '维度', key: 'DIM', type: 'num' },
      { label: 'Alpha', key: 'ALPHA', type: 'num' },
      { key: 'ALGO_KWARGS', type: 'kwargs', special: true },
      { label: 'DoRA', key: 'DORA', type: 'toggle' },
      { label: 'LoRA+ 比例', key: 'LORAPLUS_RATIO', type: 'num', hint: '1.0 = 关闭' },
    ],
    adv: [
      { label: '全部算法参数', key: 'ALGO_KWARGS', type: 'json', split: true, hint: '和上面单独列出的几行是同一份数据;没列出的 LyCORIS 参数在这里添加,如 {"rs_lora": true}' },
      { label: 'Dropout', key: 'DROPOUT', type: 'json' },
      { label: '适配器模式', key: 'ADAPTER_MODE', type: 'select', options: opt('bypass', 'merge') },
      { label: '训练 norm', key: 'TRAIN_NORMS', type: 'toggle' },
    ],
  },
  {
    key: 'optim', eyebrow: 'OPTIMIZER', title: '优化器与学习率',
    fields: [
      { label: '优化器', key: 'OPTIMIZER', type: 'select', options: opt('adamw', 'adamw16', 'adamw8bit', 'adamw8bit_kernel', 'muon', 'prodigy', 'schedule_free') },
      { label: '学习率', key: 'LR', type: 'num' },
      { label: '权重衰减', key: 'WEIGHT_DECAY', type: 'num' },
      { label: '调度器', key: 'SCHEDULE.mode', type: 'select', options: opt('cosine', 'constant', 'polynomial', 'power', 'step') },
      { label: '预热步数', key: 'SCHEDULE.warmup', type: 'num' },
      { label: '梯度裁剪', key: 'GRAD_CLIP', type: 'num' },
      { label: '梯度累积', key: 'GRAD_ACC', type: 'num' },
    ],
    adv: [
      { label: '优化器参数', key: 'OPTIMIZER_KWARGS', type: 'json' },
      { label: 'EMA', key: 'EMA', type: 'num', hint: '0 = 关闭' },
      { label: '随机种子', key: 'SEED', type: 'num' },
      { label: '衰减规则', key: 'WD_RULES', type: 'select', options: opt('moss', 'none', 'all') },
      { label: '衰减目标', key: 'WD_TARGET', type: 'select', options: opt('zero', 'start'), hint: 'start = 往训练开始时的权重拉,而不是往 0 拉;仅全量微调,内存方案选 speed 或 auto' },
      { label: '离群权重衰减', key: 'OUTLIER_DECAY', type: 'json', hint: '压住过大的权重;仅全量微调,内存方案选 speed 或 auto;如 {"rate": 5.0, "cap": 16.0}' },
      { label: '步同步', key: 'STEP_SYNC', type: 'select', options: opt('step', 'deferred'), hint: 'deferred = 少等显卡、更快;需要 EMA = 0' },
    ],
  },
  {
    key: 'objective', eyebrow: 'OBJECTIVE', title: '训练目标',
    fields: [
      { label: '时间步采样', key: 'TIMESTEP', type: 'select', options: opt('moss', 'uniform', 'logit_normal') },
      { label: '损失函数', key: 'LOSS', type: 'select', options: opt('mse', 'huber', 'l1') },
      { label: '损失加权', key: 'WEIGHTING', type: 'select', options: opt('none', 'x0', 'eps') },
    ],
    adv: [
      { label: '时间步参数', key: 'TIMESTEP_KWARGS', type: 'json' },
      { label: '残差流惩罚', key: 'STREAM_LOSS', type: 'json', hint: '抑制数值尖峰,对 fp16 有用;如 {"peak": {"weight": 0.02}},可选项 concentration / peak / rms / write' },
      { label: '惩罚探针间隔', key: 'STREAM_LOSS_PROBE', type: 'num', hint: '每 N 步记录各惩罚项的梯度;0 = 关闭' },
      { label: '蒸馏教师', key: 'TEACHER', type: 'path', ph: '留空 = 关闭', hint: '让模型同时向一个冻结的老师学;weights = 用本次的底模当老师,也可填 DiT 文件路径。要把蒸馏权重设成大于 0' },
      { label: '蒸馏权重', key: 'DISTILL_WEIGHT', type: 'num', hint: '向老师学的力度;填了蒸馏教师才能大于 0' },
      { label: '数据损失权重', key: 'HARD_WEIGHT', type: 'num', hint: '向数据集学的力度,默认 1' },
      { label: '蒸馏加权', key: 'DISTILL_WEIGHTING', type: 'select', options: [{ v: '', label: '同损失加权' }, ...opt('none', 'x0', 'eps')] },
      { label: '教师精度', key: 'TEACHER_PRECISION', type: 'select', options: opt('auto', 'compute', 'int8', 'fp8', 'fp8_compute', 'mxfp8') },
      { label: '教师残差流', key: 'TEACHER_STREAM', type: 'select', options: opt('compute', 'fp32') },
    ],
  },
  {
    key: 'memory', eyebrow: 'MEMORY', title: '显存与速度',
    fields: [
      { label: '内存方案', key: 'MEMORY_PROFILE', type: 'select', options: 'profiles' },
      { label: '底模精度', key: 'BASE_PRECISION', type: 'select', options: [{ v: '', label: '默认' }, ...opt('auto', 'compute', 'int8', 'fp8', 'fp8_compute', 'mxfp8', 'quant')] },
      { label: '编译', key: 'COMPILE', type: 'select', options: opt('off', 'block', 'model') },
    ],
    adv: [
      { label: 'int8 底模用 int8 计算', key: 'INT8_COMPUTE', type: 'select', options: [{ v: '', label: '默认(关)' }, { v: 'true', label: '开' }, { v: 'false', label: '关' }], hint: '底模是 int8 时,乘法也用 int8 做' },
      { label: 'int8 输入梯度', key: 'INT8_DGRAD', type: 'select', options: [{ v: '', label: '默认(int8)' }, ...opt('int8', '16bit')], hint: '仅 int8 计算打开时生效' },
      { label: '内核调优', key: 'TUNE', type: 'select', options: opt('table', 'off') },
      { label: '内核选择', key: 'KERNELS', type: 'json', hint: '如 {"attention_varlen": "triton"}' },
    ],
  },
  {
    key: 'sampling', eyebrow: 'SAMPLING', title: '训练中采样',
    fields: [
      { label: '每 N 步采样', key: 'SAMPLE_EVERY', type: 'num', hint: '0 = 关闭' },
      { label: '提示词', key: 'SAMPLE_PROMPTS', type: 'lines', hint: '每行一条' },
      { label: '负面提示词', key: 'SAMPLE_NEGATIVE', type: 'area' },
      { label: '尺寸 (高, 宽)', key: 'SAMPLE_SIZE', type: 'list' },
      { label: '采样步数', key: 'SAMPLE_STEPS', type: 'num' },
      { label: 'CFG', key: 'SAMPLE_CFG', type: 'num' },
    ],
    adv: [
      { label: '种子', key: 'SAMPLE_SEEDS', type: 'list' },
      { label: 'Shift', key: 'SAMPLE_SHIFT', type: 'num' },
      { label: '开训前先采样', key: 'SAMPLE_AT_START', type: 'toggle', hint: '第 0 步先出一组图,方便和训练后对比' },
      { label: '每批提示词数', key: 'SAMPLE_BATCH', type: 'num', hint: '一次一起画几条;0 = 全部一起' },
      { label: '拼图每行张数', key: 'SAMPLE_COLUMNS', type: 'num', hint: '每次采样另拼一张大图;0 = 不拼' },
    ],
  },
  {
    key: 'save', eyebrow: 'SAVE', title: '保存与导出',
    fields: [
      { label: '每 N 步保存', key: 'SAVE_EVERY', type: 'num' },
      { label: '保留最近 N 个', key: 'KEEP_LAST', type: 'num' },
      { label: '导出格式', key: 'SAVE_FORMAT', type: 'select', options: [{ v: 'comfy', label: 'comfy(ComfyUI)' }, { v: 'hf', label: 'hf(diffusers)' }, { v: 'both', label: 'both(两种都要)' }, { v: 'none', label: 'none(不导出)' }] },
      { label: '同时导出合并模型', key: 'SAVE_MERGED', type: 'toggle', hint: '把适配器并进底模,另存一个完整模型;体积很大' },
      { label: '从检查点恢复', key: 'RESUME', type: 'text', ph: 'latest 或检查点目录', hint: '接着上次的步数继续练' },
      { label: '从旧权重开始', key: 'INIT_FROM', type: 'path', ph: '检查点目录', hint: '拿别的运行的成果当起点,步数从 0 重新算' },
    ],
    adv: [
      { label: '每 N 分钟保存', key: 'SAVE_MINUTES', type: 'num' },
      { label: '检查点里也放导出', key: 'CHECKPOINT_EXPORT', type: 'toggle', hint: '关掉可省硬盘' },
      { label: '合并 q/k/v 键', key: 'SAVE_FUSED_QKV', type: 'toggle', hint: '仅 comfy 格式:三份键写成一份' },
    ],
  },
  {
    key: 'logging', eyebrow: 'LOGGING', title: '日志',
    fields: [
      { label: '记录器', key: 'LOGGER', type: 'select', options: opt('console', 'wandb') },
      { label: '项目名', key: 'PROJECT', type: 'text' },
      { label: '每 N 步打印', key: 'LOG_EVERY', type: 'num' },
    ],
    adv: [
      { label: '指标详细度', key: 'METRICS_LEVEL', type: 'select', options: opt('train', 'bench', 'debug'), hint: '越往后,Loss 页能看的曲线越多' },
    ],
  },
]

export const KNOB_FIELDS = GROUPS.flatMap(g => [...g.fields, ...g.adv])
  .filter(f => !f.special && !f.type.startsWith('layer:'))

// 数字显示:很小或很大的数用科学记数法(0.0001 -> 1e-4),其余原样
function number(v) {
  const a = Math.abs(v)
  return a && (a < 1e-3 || a >= 1e7) ? v.toExponential().replace('e+', 'e') : String(v)
}

// 像素面积显示:正方形写成 "边,边",否则原数
function pixels(v) {
  const side = Math.sqrt(v)
  return Number.isInteger(side) ? side + ',' + side : String(v)
}

// 像素面积输入:"宽,高" / "宽x高" / "宽*高" 相乘;单个数(含 1e6)原样交给后端
export function parsePixels(text) {
  const parts = String(text).trim().split(/\s*[,x×*]\s*/i)
  if (parts.length !== 2) return String(text).trim()
  const [w, h] = parts.map(Number)
  return Number.isFinite(w) && Number.isFinite(h) ? String(w * h) : String(text).trim()
}

// 后端旋钮值 -> 控件显示值
export function display(type, v) {
  if (type === 'toggle') return !!v
  if (v === null || v === undefined) return ''
  if (type === 'lines') return (v || []).join('\n')
  if (type === 'list') return (v || []).join(', ')
  if (type === 'json') return JSON.stringify(v)
  if (type === 'pixels' && typeof v === 'number') return pixels(v)
  if (typeof v === 'number') return number(v)
  return String(v)
}

// 控件显示值 -> 提交给后端的值(后端按旋钮原类型转换,整数也接受 1e4)
export function submitted(type, v) {
  if (type === 'lines') return String(v).split('\n').map(s => s.trim()).filter(Boolean)
  if (type === 'pixels') return parsePixels(v)
  return v
}
