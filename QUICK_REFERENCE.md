# Waveware 快速参考

## 核心功能摘要

### 版本演进
- **v1.0.0**: 基础Modbus控制（通道→信号→逻辑）
- **v1.1.0**: + 自定义单元块界面（编辑/监控模式）
- **v1.2.0**: + 计算通道功能（公式转换）

### 访问地址
```
主界面:      http://127.0.0.1:5000/
自定义界面:  http://127.0.0.1:5000/custom
计算API:    http://127.0.0.1:5000/api/calculations
```

### 文件结构
```
关键文件:
  app.py                    # 主应用
  config.json              # 配置文件
  CHANGELOG.md            # 修改记录 ✓
  DEPLOYMENT_GUIDE.md     # 部署指南 ✓
  update_system.sh        # 更新脚本 ✓
  config_template.json    # 配置模板 ✓

功能目录:
  modules/calculator.py   # 计算引擎
  routes/custom_routes.py # 自定义界面
  routes/calc_routes.py   # 计算API
  templates/custom_blocks.html # 自定义界面
```

## 常用命令

### 启动应用
```bash
cd waveware
source wavewareenv/bin/activate
python app.py
# 或使用更新脚本
./update_system.sh check
```

### 备份恢复
```bash
# 备份
./update_system.sh backup

# 部署到新环境
./update_system.sh deploy /新路径

# 从备份恢复
./update_system.sh update backup_xxx.tar.gz
```

### 计算通道管理
```bash
# 查看示例
curl http://localhost:5000/api/calculations/examples

# 创建计算通道
curl -X POST http://localhost:5000/api/calculations \
  -H "Content-Type: application/json" \
  -d '{"id":"calc1","config":{"name":"温度补偿","formula":"temp*1.1+2.5","inputs":{"temp":{"signal":"温度","default":20}},"output_signal":"补偿温度"}}'
```

## 配置要点

### 计算通道公式示例
```python
# 4-20mA转百分比
(mA_input - 4) / 16 * 100

# 温度补偿
raw_temp * 1.1 + 2.5

# 压力转换 (MPa→bar)
pressure_mpa * 10

# 用户输入转4-20mA（带限制）
min(max(user_value, 4), 20)
```

### 信号绑定流程
1. **配置通道** (AI/DI/AO/DO)
2. **创建信号** → 绑定到通道
3. **配置计算** → 输入信号 → 公式 → 输出信号
4. **设置逻辑** → 条件 → 动作
5. **运行控制** → 待机/运行模式

## 故障排查

### 快速检查
```bash
# 1. 系统完整性
./update_system.sh check

# 2. 端口占用
lsof -i :5000

# 3. 依赖检查
python -c "import flask, pymodbus; print('OK')"

# 4. 日志查看
tail -f waveware.log  # 如果启用了日志
```

### 常见问题
1. **自定义界面配置丢失**
   - 原因：浏览器localStorage被清除
   - 解决：定期导出配置或使用服务器存储

2. **计算通道不生效**
   - 检查：是否启用、输入信号是否存在、公式语法正确
   - 验证：通过API测试计算 `POST /api/calculations/<id>/calculate`

3. **串口通信失败**
   - 权限：`sudo chmod 666 /dev/rs485_portA`
   - 配置：确认端口路径、波特率、从站地址

## 更新流程

### 从旧版本升级
1. **备份** `./update_system.sh backup`
2. **查看变更** `cat CHANGELOG.md`
3. **应用更新** 复制新增文件
4. **合并配置** 参考 `config_template.json`
5. **测试验证** 访问所有界面和功能

### 新增功能启用
| 功能 | 启用步骤 | 验证方法 |
|------|----------|----------|
| 自定义界面 | 复制文件+注册路由 | 访问 `/custom` |
| 计算通道 | 复制文件+更新配置 | API测试计算 |
| 单位转换 | 配置计算公式 | 查看计算结果 |

## 开发提示

### 添加新功能
1. 记录需求到 `CHANGELOG.md`
2. 更新 `DEPLOYMENT_GUIDE.md`
3. 提供配置模板
4. 更新快速参考
5. 测试向后兼容性

### 配置管理
- **生产环境**: 使用 `config.json` + 环境变量
- **开发环境**: 使用模板生成配置
- **版本控制**: 备份重要配置，不保存敏感信息

---

## 紧急恢复

### 系统无法启动
1. 检查Python和依赖
2. 恢复最近备份
3. 使用最小配置测试
4. 逐步添加功能模块

### 数据丢失
1. 从备份恢复 `config.json`
2. 重新配置自定义界面
3. 通过API重建计算通道

---

*最后更新: 2026-11-30*  
*参考完整文档: CHANGELOG.md, DEPLOYMENT_GUIDE.md*