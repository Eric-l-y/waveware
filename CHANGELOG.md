# Waveware 修改日志

记录用户需求和对应的系统修改，便于在不同环境下持续更新。

## 版本历史

### v1.6.0 - 2026-12-17
**完整设备配置与扫描运行时集成**

**用户需求**：
- 完整配置四个Modbus模块和32个通道信号
- 使API使用扫描运行时进行数据处理

**对应修改**：
1. `config.json`：完整配置更新
   - AI模块：16个通道配置（端口B：8个0-10V通道，端口D：8个4-20mA通道）
   - AO模块：16个通道配置（端口A：8个0-10V通道，端口C：8个0-20mA通道）
   - 信号定义：32个AI/AO信号与通道绑定
   - 数据标准化：所有数值类型使用浮点数表示
   - 通道描述改进：包含设备类型和范围信息
2. `routes/auto_routes.py` 和 `routes/channel_routes.py`：
   - 统一使用 `services/auto_control_with_calc.py` 的 `get_runtime`
   - 确保API调用使用扫描运行时数据
3. 配置标准化：
   - 所有数值使用浮点数（如 `1000.0` 替代 `1000`）
   - 统一信号命名规范（`AI_1` 到 `AI_16`，`AO_1` 到 `AO_16`）
   - 改进通道描述信息

**迁移**：
1. 替换现有的 `config.json` 文件
2. 重启应用以加载新配置
3. 系统将自动识别32个通道并进行数据扫描

---

### v1.5.2 - 2026-12-17
**信号重命名功能**

**用户需求**：
- 信号列表支持在线重命名
- 信号名更改后自动更新相关配置（逻辑规则、安全设置等）

**对应修改**：
1. `modules/channel_manager.py`：
   - 新增 `rename_signal(old_name, new_name)` 函数
   - 信号名长度限制（1-32字符）
   - 重命名时自动更新相关配置：
     - 逻辑规则中的触发信号
     - 逻辑规则中的动作信号
     - 安全故障处理配置中的信号
2. `routes/signal_routes.py`：
   - `PUT /api/signals/<name>` 支持信号重命名
   - 同一端点同时支持 `PUT`（重命名）和 `DELETE`（删除）
3. `templates/index.html`：
   - 信号列表中的信号名称改为可编辑输入框
   - 添加"保存"按钮用于重命名操作
   - 输入框宽度设为160px以适配中英文信号名

**迁移**：
1. 更新 `modules/channel_manager.py`、`routes/signal_routes.py`、`templates/index.html`
2. 重启应用后，信号列表页可直接编辑信号名称

---

### v1.5.0 - 2026-12-07
**界面改成深色监控面板**

**用户需求**：
- 控制界面看起来要接近深色仪表盘：窄侧栏、顶栏、分块面板，数值用绿到红的弧形表盘

**对应修改**：
1. `templates/index.html`：左侧导航、深色顶栏和面板。运行页每个信号是一块表盘，弧线按通道量程计算。
2. `templates/custom_blocks.html`：同样的深色外壳。编辑、监控、单元块收到左侧图标栏。单元块和画布上的数值框都画弧形表盘。原先的浅色默认配色在画面上按深色面板显示。

---

### v1.4.0 - 2026-12-06
**完成：图形编辑收尾，布局按次写入服务器**

**状态**：与 v1.3.0 的画布改动一起提交。

**用户需求**：
- 把「下一步计划」里图形编辑未完成的项做完
- 每次修改布局都留下可恢复的历史

**对应修改**：
1. 打开 `/custom` 后直接进入编辑画布，不再先落在旧单元块列表上。
2. 增加「单元块」模式，原来的卡片编辑还能用。编辑 / 监控来回切换会重新打开被禁用的工具，鼠标监听只绑定一次。
3. 点击位置按画布实际显示尺寸换算，窗口变窄时不再点偏。
4. 数值闪烁、背景闪烁每 250ms 重画，不再等 2 秒轮询。
5. 数值框可以绑定输入和输出信号。选中数值框时，工具栏上的动态效果会回填当前设置。页头文案改成图形编辑说明。
6. 修复 `renderBlock` 里未定义的 `signalName`。这个错误会让页面初始化中断，画布监听绑不上。单元块的添加和编辑只在「单元块」模式里出现。
7. 新增 `modules/graphic_layout.py` 和三个接口：
   - `GET /api/graphic-layout` — 当前布局和历史摘要
   - `PUT /api/graphic-layout` — 保存；内容有变化时把上一版放进历史，最多 30 条
   - `POST /api/graphic-layout/restore` — 按 id 恢复，当前版会先记入历史
8. 数据写在 `graphic_layout.json`（已加入 `.gitignore`），不放进 `config.json`，避免通道保存时被规范化丢掉。浏览器 `localStorage` 仍作一份本机副本；服务器为空而本机有布局时，会自动上传一次。

**迁移**：
1. 更新 `templates/custom_blocks.html`、`routes/custom_routes.py`，并带上 `modules/graphic_layout.py`
2. 首次在编辑模式改动画布后，同目录会出现 `graphic_layout.json`
3. 换机器时要单独拷贝这个文件，它不在 `config.json` 里

---

### v1.3.0 - 2026-12-06
**新增：自定义界面图形编辑画布**

**状态**：画布本身在 v1.3.0 写完，收尾项见 v1.4.0。与 v1.4.0 一起提交。

**对应修改**：
1. `/custom` 的编辑、监控两个按钮改为进入图形画布，不再默认展示原来的单元块网格。
2. 画布支持方框、文字、数值框。可点选、拖动、拉角缩放，属性面板可改标签、位置、尺寸、文字。
3. 数值框可绑定信号，按 `{value} {unit}` 显示实时值；轮询仍为 2 秒。
4. 数值超过阈值时可设数值闪烁、背景闪烁或变色，并画一个警报圆点。
5. 布局写入浏览器 `localStorage` 键 `graphicLayout`，刷新后读回。清空前有确认。

**尚未完成**（已在 v1.4.0 处理）：
- 打开页面自动进入画布、模式切换、点击坐标、连续闪烁、输出信号绑定、布局历史、单元块入口、页头和效果回填。

---

### v1.2.1 - 2026-11-30
**修复：自定义界面信号显示问题**

**问题描述**：
- 自定义单元块界面编辑模式下可用信号为空
- 新安装系统没有预配置信号和通道
- 用户无法开始使用自定义界面

**对应修改**：
1. 改进 `templates/custom_blocks.html`：
   - 添加信号加载失败提示
   - 显示"无可用信号"的友好提示
   - 提供前往主界面配置的链接
   - 添加"添加示例信号"按钮（测试用）

2. 新增 `config_with_examples.json`：
   - 完整的示例配置
   - 包含AI、DI、AO、DO通道
   - 预定义信号绑定
   - 计算通道示例
   - 逻辑规则示例

3. 新增 `quick_setup_examples.sh`：
   - 一键切换到示例配置
   - 自动备份原有配置
   - 显示配置摘要

4. 改进信号选择下拉菜单：
   - 无信号时显示特殊提示
   - 添加配置引导链接
   - 视觉提示（黄色边框）

**解决方案**：
```bash
# 方法1：使用示例配置
./quick_setup_examples.sh

# 方法2：手动配置
1. 访问主界面 http://127.0.0.1:5000/
2. 在AI/DI/AO/DO页添加通道
3. 在信号页绑定信号名
4. 刷新自定义界面

# 方法3：通过API添加示例
在自定义界面点击"添加示例信号"按钮
```

**配置文件对比**：
- `config.json` - 当前使用配置
- `config_with_examples.json` - 完整示例配置
- `config_example_with_calculations.json` - 计算通道示例
- `config_template.json` - 带注释的配置模板

---

### v1.2.0 - 2026-11-30
**新增：计算通道功能**

**用户需求**：
- 增加计算通道，用户输入值经过计算后转换成4-20mA信号
- AI信号由4～20mA/0-10V通过计算公式转换成其他值显示

**对应修改**：
1. 新增 `modules/calculator.py` - 计算公式引擎
   - 支持自定义公式计算
   - 数学函数支持（sqrt, sin, cos, log, exp等）
   - 变量输入和常量配置

2. 新增 `routes/calc_routes.py` - 计算通道API
   - `GET /api/calculations` - 列出所有计算通道
   - `POST /api/calculations` - 创建计算通道
   - `POST /api/calculations/<id>/calculate` - 执行计算
   - `GET /api/calculations/examples` - 获取示例公式

3. 新增 `services/auto_control_with_calc.py` - 增强版控制服务
   - 集成计算通道到扫描循环
   - 自动执行计算并缓存结果
   - 计算通道结果可用于逻辑规则

4. 示例配置文件 `config_example_with_calculations.json`
   - 4-20mA信号处理示例
   - 温度补偿示例
   - 单位转换示例

5. 更新 `app.py`
   - 注册计算通道路由
   - 使用增强版控制服务

**计算示例**：
```python
# 4-20mA转百分比
公式: (mA_input - 4) / 16 * 100

# 用户输入转4-20mA
公式: user_value  # 直接输出用户输入值
范围限制: 4-20mA

# 温度补偿
公式: raw_temp * 1.1 + 2.5
```

---

### v1.1.0 - 2026-11-30  
**新增：自定义单元块界面**

**用户需求**：
- 可编辑模式和监控模式
- 可编辑模式下可以自由设定单元块
- 每个单元块绑定端口，显示实时值
- 监控模式下只能在允许输入的单元里输入
- 输入的值通过计算后写入Modbus设备

**对应修改**：
1. 新增 `templates/custom_blocks.html` - 自定义界面
   - 两种模式：编辑模式（紫色）和监控模式（绿色）
   - 可添加、删除、配置单元块
   - 每个块绑定信号，显示实时值
   - 输入控制可写入设备

2. 新增 `routes/custom_routes.py` - 自定义界面路由
   - `GET /custom` - 访问自定义界面

3. 更新 `app.py` - 注册自定义路由

**界面功能**：
- 编辑模式：配置单元块（标题、信号、类型、单位）
- 监控模式：仅允许输入的单元可操作
- 实时更新：每2秒自动刷新数据
- 本地存储：配置保存到浏览器localStorage

---

### v1.0.0 - 2026-11-29
**基础版本**

**系统功能**：
- Flask Web控制界面
- Modbus设备通信（AI、DI、AO、DO）
- 三层结构：通道 → 信号 → 逻辑规则
- 实时数据监控
- 故障安全机制

**配置文件结构**：
```json
{
  "ports": {"A": "/dev/rs485_portA", ...},
  "baudrate": 9600,
  "channels": {"ai": {...}, "ao": {...}, ...},
  "signals": {...},
  "logic": [...],
  "safety": {...}
}
```

**访问方式**：
- 主界面：`http://127.0.0.1:5000/`
- 包含配置页：AI、DI、AO、DO、信号、逻辑、通信

---

## 部署指南

### 环境准备
```bash
cd /Users/ly/Desktop/waveware
python3 -m venv wavewareenv
source wavewareenv/bin/activate
pip install flask pymodbus
```

### 启动应用
```bash
python app.py
```

### 访问地址
1. **原版界面**：`http://127.0.0.1:5000/`
   - 完整配置功能
   - 设备通道管理
   - 逻辑规则设置

2. **自定义界面**：`http://127.0.0.1:5000/custom`
   - 打开即进入图形画布：方框、文字、数值框
   - 编辑 / 监控 / 单元块
   - 布局和历史：`GET/PUT /api/graphic-layout`，恢复：`POST /api/graphic-layout/restore`

3. **计算通道API**：`http://127.0.0.1:5000/api/calculations`
   - 管理计算通道
   - 执行计算公式
   - 获取计算示例

---

## 配置迁移

### 从v1.0.0升级到v1.1.0+
1. 备份原有 `config.json`
2. 添加新路由和模板文件
3. 启动应用访问 `/custom` 界面
4. 配置自定义单元块

### 从v1.1.0升级到v1.2.0+
1. 添加计算模块文件
2. 更新配置文件支持计算通道
3. 重启应用使用增强版控制服务
4. 通过API创建计算通道

### 从v1.2.1到v1.4.0
1. 替换 `templates/custom_blocks.html`、`routes/custom_routes.py`
2. 增加 `modules/graphic_layout.py`
3. 打开 `/custom` 即进入画布；改动写入 `graphic_layout.json`，并保留最近 30 次历史
4. 换电脑部署时单独拷贝 `graphic_layout.json`

---

## 文件清单

### 核心文件
```
waveware/
├── app.py                      # Flask主应用
├── config.json                 # 主配置文件
├── config_example_with_calculations.json  # 计算通道示例配置
├── CHANGELOG.md               # 本修改日志
├── README.md                  # 原版说明
├── README.en.md              # 英文说明
├── state.py                   # PID状态
│
├── modules/                   # 功能模块
│   ├── channel_manager.py     # 通道管理
│   ├── logic_engine.py        # 逻辑引擎
│   ├── modbus_*.py           # Modbus通信
│   ├── electrolyzer.py       # 电解电源
│   ├── pid.py                # PID控制器
│   ├── calculator.py         # 计算通道引擎
│   ├── graphic_layout.py     # 图形布局与历史
│   └── __init__.py
│
├── routes/                    # API路由
│   ├── channel_routes.py     # 通道API
│   ├── signal_routes.py      # 信号API
│   ├── logic_routes.py       # 逻辑API
│   ├── auto_routes.py        # 自动控制API
│   ├── ai_routes.py          # AI API
│   ├── di_routes.py          # DI API
│   ├── ao_routes.py          # AO API
│   ├── do_routes.py          # DO API
│   ├── pid_routes.py         # PID API
│   ├── custom_routes.py      # 新增：自定义界面路由
│   ├── calc_routes.py        # 新增：计算通道API
│   └── __init__.py
│
├── services/                  # 服务层
│   ├── auto_control.py       # 原版自动控制
│   └── auto_control_with_calc.py  # 新增：带计算通道的控制服务
│
└── templates/                 # 网页模板
    ├── index.html            # 原版界面
    └── custom_blocks.html    # 自定义界面（图形画布，v1.4.0 起布局写入服务器）
```

---

## 常见问题

### Q: 如何添加新的计算通道？
A: 
1. 通过API：`POST /api/calculations`
2. 直接修改 `config.json` 添加 `calculations` 字段
3. 重启应用生效

### Q: 自定义界面配置丢失了？
A: 服务器上的当前布局和最近 30 次历史在 `graphic_layout.json`。浏览器里还有一份 `graphicLayout` 副本。清站点数据后，重新打开页面会从服务器拉回。这个文件不在 git 里，换机器要单独拷贝。

### Q: 计算通道如何绑定到输出？
A: 
1. 在计算通道配置中设置 `output_signal`
2. 在 `signals` 中创建同名信号
3. 信号绑定到具体的AO/DO通道
4. 计算通道结果会自动写入绑定通道

### Q: 如何备份配置？
A: 
1. 备份 `config.json` 文件
2. 导出浏览器localStorage中的自定义配置
3. 记录计算通道的API调用

---

## 下一步计划

### 仍待实现
1. **配置导入导出** - 备份和恢复完整配置。图形布局在 `graphic_layout.json`，不在 `config.json`，导出时要一起带上。
2. **计算通道图形化配置** - 可视化公式编辑器
3. **历史数据存储** - 运行数据记录和趋势，不是界面布局历史
4. **多语言支持** - 中英文界面切换
5. **移动端适配** - 图形画布按桌面宽度设计，小屏还没有单独布局

### 优化建议
1. **性能优化** - 减少扫描循环的资源占用
2. **错误处理** - 更详细的故障诊断
3. **文档完善** - 详细的API文档和使用示例
4. **测试覆盖** - 单元测试和集成测试

---

## 联系与支持

如有问题或新需求，请记录在此文件中，保持修改的连续性和可追溯性。

**修改原则**：
1. 每次修改都记录在此日志中
2. 说明用户需求和对应实现
3. 保持向后兼容性
4. 提供迁移指南

**版本号规则**：
- 主版本.次版本.修订版本
- 重大功能更新：增加主版本
- 新增功能：增加次版本  
- 问题修复：增加修订版本

---
*最后更新：2026-12-17*

---

## 当前问题解决流程

### 新用户使用自定义界面
1. 首次访问 `/custom` 看到"无可用信号"提示
2. 点击链接前往主界面配置
3. 或点击"添加示例信号"快速测试
4. 或运行 `./quick_setup_examples.sh` 一键配置

### 现有用户信号为空
1. 检查 `config.json` 是否有信号配置
2. 使用示例配置或手动添加
3. 重启应用生效

### 配置迁移
1. 备份原有配置
2. 合并示例配置到现有配置
3. 测试信号加载